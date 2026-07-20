"""Deterministic, read-only plan completion summaries."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any

from .attempt_logs import enumerate_log_attempts
from .models import PlanSpec
from .planner import load_tasks
from .provider_errors import ERROR_CATEGORIES, ProviderErrorCategory, classify_agent_failure
from .results import ResultReadError, read_json_result, write_json_atomic
from .routing import load_routing, route_task


def _read_object(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _state(root: Path, plan_id: str, task_id: str) -> dict[str, Any]:
    return _read_object(root / ".orchestrator" / "state" / plan_id / f"{task_id}.json") or {
        "task_id": task_id,
        "state": "planned",
    }


_IDENTIFIER_KEYS = (
    "implementation_commit",
    "commit",
    "commit_id",
    "artifact_id",
    "artifact_identifier",
)


def _identifiers(result: Any) -> tuple[str, ...]:
    """Return identifiers explicitly recorded by a complete agent result."""
    if not isinstance(result, dict):
        return ()
    containers = [result]
    containers.extend(
        value for key in ("implementation", "metadata", "artifact")
        if isinstance((value := result.get(key)), dict)
    )
    values = {
        value.strip()
        for container in containers
        for key in _IDENTIFIER_KEYS
        if isinstance((value := container.get(key)), str) and value.strip()
    }
    return tuple(sorted(values))


def _finding_list(result: dict[str, Any] | None, key: str) -> list[Any]:
    value = result.get(key, []) if result else []
    return value if isinstance(value, list) else []


def _review_summary(root: Path, plan_id: str, task_id: str, state: dict[str, Any]) -> tuple[Any, ...]:
    """Select the current review by commit, then by the highest attempt number."""
    records: list[dict[str, Any]] = []
    attempts = enumerate_log_attempts(root / ".orchestrator" / "logs" / plan_id / task_id)
    numbered = {attempt.number for attempt in attempts if attempt.number is not None}
    recorded_total = state.get("attempts")
    missing_numbers = (
        [number for number in range(1, recorded_total + 1) if number not in numbered]
        if isinstance(recorded_total, int) and recorded_total > 0
        else []
    )
    for position, attempt in enumerate(attempts):
        review_path = attempt.stage("review").final
        if not review_path.is_file():
            continue
        review = _read_object(review_path)
        implementation = _read_object(attempt.stage("implementation").final)
        identifiers = tuple(sorted(set(_identifiers(review)) | set(_identifiers(implementation))))
        recorded_attempt = review.get("attempt") if review else None
        if attempt.number is not None:
            label = attempt.number
        elif isinstance(recorded_attempt, int) and recorded_attempt > 0:
            label = recorded_attempt
        elif len(missing_numbers) == 1:
            # The harness historically kept the newest attempt flat while
            # archiving prior attempts as attempt-NNN directories.  Infer the
            # flat attempt only when the state counter leaves one unique gap.
            label = missing_numbers[0]
        else:
            label = 1
        records.append({"attempt": label, "rank": (label, position), "identifiers": identifiers, "review": review, "malformed": review is None})
    if not records:
        return None, False, [], []
    commit = state.get("implementation_commit")
    matches = [r for r in records if isinstance(commit, str) and commit and r["identifiers"] == (commit,)]
    current = matches[0] if len(matches) == 1 else max(records, key=lambda r: r["rank"])
    historical_blocking: list[dict[str, Any]] = []
    historical_non_blocking: list[dict[str, Any]] = []
    for record in records:
        if record is current:
            continue
        historical_blocking.extend({"attempt": record["attempt"], "finding": f} for f in _finding_list(record["review"], "blocking_findings"))
        historical_non_blocking.extend({"attempt": record["attempt"], "finding": f} for f in _finding_list(record["review"], "non_blocking_findings"))
    return current["review"], current["malformed"], historical_blocking, historical_non_blocking


def _verification_records(result: Any) -> list[dict[str, Any]]:
    """Extract only explicit deterministic-test records from one final result."""
    if not isinstance(result, dict):
        return []

    raw_records: list[Any] = []
    if isinstance(result.get("test_outcomes", result.get("tests")), (list, dict)):
        raw_records.append(result)
    for key in ("deterministic_test_results", "verification_records"):
        value = result.get(key)
        if isinstance(value, dict):
            raw_records.append(value)
        elif isinstance(value, list):
            # A list of per-command outcomes is one result; a list of records is
            # chronological and the final complete record is the newest.
            if value and all(
                isinstance(item, dict) and isinstance(item.get("command"), str)
                for item in value
            ):
                raw_records.append({"test_outcomes": value})
            else:
                raw_records.extend(value)

    records: list[dict[str, Any]] = []
    for position, value in enumerate(raw_records):
        if not isinstance(value, dict):
            continue
        outcomes = value.get("test_outcomes", value.get("tests"))
        if not isinstance(outcomes, (list, dict)):
            continue
        records.append({
            "outcomes": outcomes,
            "status": value.get("verification_outcome", value.get("outcome", value.get("status"))),
            "position": position,
        })
    return records


def _record_outcomes(commands: tuple[str, ...], record: dict[str, Any] | None) -> list[dict[str, str]]:
    if record is None:
        return [{"command": command, "last_known_outcome": "unknown"} for command in commands]
    raw = record["outcomes"]
    by_command: dict[str, str] = {}
    if isinstance(raw, dict):
        by_command = {str(command): _outcome(value) for command, value in raw.items()}
    elif isinstance(raw, list):
        for value in raw:
            if isinstance(value, dict) and isinstance(value.get("command"), str):
                by_command[value["command"]] = _outcome(value.get("outcome", value.get("returncode", value.get("status"))))
    default = _outcome(record["status"])
    return [
        {"command": command, "last_known_outcome": by_command.get(command, default)}
        for command in commands
    ]


def _outcome(value: Any) -> str:
    if value is True or value == 0 or (isinstance(value, str) and value.lower() in {"passed", "pass", "success", "succeeded"}):
        return "passed"
    if value is False or (isinstance(value, int) and value != 0) or (isinstance(value, str) and value.lower() in {"failed", "fail", "failure"}):
        return "failed"
    return "unknown"


def _attempt_failure(attempt: Any) -> str | None:
    paths = attempt.stage("implementation")
    try:
        stdout = paths.stdout.read_text(encoding="utf-8", errors="replace")
    except OSError:
        stdout = ""
    try:
        stderr = paths.stderr.read_text(encoding="utf-8", errors="replace")
    except OSError:
        stderr = ""
    category = classify_agent_failure(1, stdout, stderr, paths.final.is_file())
    if category in (None, ProviderErrorCategory.UNKNOWN_AGENT_FAILURE):
        return None
    return category.value


def _test_summary(
    root: Path,
    plan_id: str,
    task_id: str,
    commands: tuple[str, ...],
    state: dict[str, Any],
) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    """Select current tests only through a unique commit-to-attempt mapping."""
    attempts: list[dict[str, Any]] = []
    log_root = root / ".orchestrator" / "logs" / plan_id / task_id
    for attempt in enumerate_log_attempts(log_root):
        final_path = attempt.stage("implementation").final
        result: Any = None
        result_state = "missing"
        if final_path.is_file():
            try:
                result = read_json_result(final_path)
                result_state = "complete"
            except ResultReadError:
                result_state = "incomplete"
        identifiers = _identifiers(result)
        records = _verification_records(result)
        attempts.append({
            "attempt": attempt.number,
            "implementation_commit": identifiers[0] if len(identifiers) == 1 else None,
            "identifiers": identifiers,
            "result_state": result_state,
            "test_record": records[-1] if records else None,
            "provider_failure_category": _attempt_failure(attempt),
        })

    history = [
        {
            "attempt": attempt["attempt"],
            "implementation_commit": attempt["implementation_commit"],
            "implementation_result": attempt["result_state"],
            "provider_failure_category": attempt["provider_failure_category"],
            "test_commands": _record_outcomes(commands, attempt["test_record"]),
        }
        for attempt in attempts
    ]

    commit = state.get("implementation_commit")
    if not isinstance(commit, str) or not commit:
        return _record_outcomes(commands, None), history
    matches = [attempt for attempt in attempts if attempt["identifiers"] == (commit,)]
    selected = matches[0]["test_record"] if len(matches) == 1 else None
    return _record_outcomes(commands, selected), history


def _categories(root: Path, plan_id: str, task_id: str, state: dict[str, Any]) -> list[str]:
    values = {str(state.get("last_error_category"))} if state.get("last_error_category") else set()
    text = "\n".join(str(value) for value in state.get("errors", []))
    values.update(category for category in ERROR_CATEGORIES if category in text)
    for attempt in enumerate_log_attempts(root / ".orchestrator" / "logs" / plan_id / task_id):
        for stage in ("implementation", "review"):
            paths = attempt.stage(stage)
            try:
                stdout = paths.stdout.read_text(encoding="utf-8", errors="replace")
                stderr = paths.stderr.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            category = classify_agent_failure(1, stdout, stderr, paths.final.is_file())
            if category and category != ProviderErrorCategory.UNKNOWN_AGENT_FAILURE:
                values.add(category.value)
    return sorted(values)


class PlanTaskEnumerationError(OSError):
    """State contains a task that has no plan or amendment authorization."""


def _amended_task_ids(plan: PlanSpec) -> tuple[str, ...]:
    raw = _read_object(plan.path)
    amendments = raw.get("amendments", []) if raw else []
    result: list[str] = []
    for amendment in amendments if isinstance(amendments, list) else []:
        task_id = amendment.get("omitted_task_id") if isinstance(amendment, dict) else None
        if isinstance(task_id, str) and task_id.startswith("TASK-") and task_id not in result:
            result.append(task_id)
    return tuple(result)


def _summary_task_ids(root: Path, plan: PlanSpec) -> tuple[str, ...]:
    amended = _amended_task_ids(plan)
    state_dir = root / ".orchestrator" / "state" / plan.plan_id
    state_ids = {p.stem for p in state_dir.glob("TASK-*.json") if p.is_file()} if state_dir.is_dir() else set()
    unauthorized = sorted(state_ids - set(plan.task_ids) - set(amended))
    if unauthorized:
        raise PlanTaskEnumerationError(f"State tasks absent from plan and amendments for {plan.plan_id}: " + ", ".join(unauthorized))
    return plan.task_ids + tuple(task_id for task_id in amended if task_id not in plan.task_ids)


def _merge_commit_reachable(root: Path, plan: PlanSpec, merge_commit: Any) -> bool:
    if not isinstance(merge_commit, str) or re.fullmatch(r"[0-9a-fA-F]{40}", merge_commit) is None:
        return False
    git = shutil.which("git")
    if git is None:
        return False
    try:
        result = subprocess.run(  # noqa: S603 - argv only; commit is validated.
            [git, "-C", str(root), "merge-base", "--is-ancestor", merge_commit, plan.integration_branch],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
    except OSError:
        return False
    return result.returncode == 0


def _resolution(root: Path, plan: PlanSpec, state: dict[str, Any], states: dict[str, dict[str, Any]], verdicts: dict[str, Any]) -> tuple[str, str | None]:
    reason = state.get("closure_reason")
    is_followup = isinstance(reason, str) and (reason == "resolved_by_followup" or reason.startswith("resolved_by_"))
    if not is_followup:
        return ("closed", None) if state.get("state") == "closed" else ("unresolved", None)
    resolved_by = state.get("resolved_by")
    if state.get("state") != "closed":
        return "resolution_incomplete", "follow-up resolution recorded but source task is not closed"
    if not isinstance(resolved_by, str) or not resolved_by:
        return "resolution_incomplete", "follow-up resolution has no resolved_by task"
    current_id = resolved_by
    visited: set[str] = set()
    while True:
        if current_id in visited:
            return "resolution_incomplete", f"follow-up resolution chain contains a cycle at {current_id}"
        visited.add(current_id)
        resolver = states.get(current_id)
        if resolver is None:
            return "resolution_incomplete", f"resolving task {current_id} is absent from the plan summary"
        if resolver.get("state") != "closed":
            return "resolution_incomplete", f"resolving task {current_id} is not closed"
        if verdicts.get(current_id) in {"approved", "approved_with_non_blocking_findings"}:
            merge_commit = resolver.get("merge_commit")
            if not isinstance(merge_commit, str) or not merge_commit:
                return "resolution_incomplete", f"resolving task {current_id} has no merge_commit"
            if not _merge_commit_reachable(root, plan, merge_commit):
                return "resolution_incomplete", f"resolving task {current_id} merge_commit is not reachable from {plan.integration_branch}"
            return "resolved_by_followup", None
        resolver_reason = resolver.get("closure_reason")
        next_id = resolver.get("resolved_by")
        if not (
            isinstance(resolver_reason, str)
            and (resolver_reason == "resolved_by_followup" or resolver_reason.startswith("resolved_by_"))
            and isinstance(next_id, str)
            and next_id
        ):
            return "resolution_incomplete", f"resolving task {current_id} has no approved-family verdict or complete follow-up resolution"
        current_id = next_id


def build_completion_summary(root: Path, plan: PlanSpec) -> dict[str, Any]:
    """Build a stable summary without creating files or executing agents."""
    task_ids = _summary_task_ids(root, plan)
    tasks = load_tasks(root, replace(plan, task_ids=task_ids))
    routing = load_routing(root)
    states = {task_id: _state(root, plan.plan_id, task_id) for task_id in task_ids}
    reviews = {task_id: _review_summary(root, plan.plan_id, task_id, states[task_id]) for task_id in task_ids}
    verdicts = {task_id: states[task_id].get("verdict") or (reviews[task_id][0] or {}).get("verdict") for task_id in task_ids}
    summaries: list[dict[str, Any]] = []
    unresolved: list[dict[str, str]] = []
    for task_id in task_ids:
        task = tasks[task_id]
        state = states[task_id]
        route = route_task(task, routing)
        review, malformed_review, historical_blocking, historical_non_blocking = reviews[task_id]
        blocking = _finding_list(review, "blocking_findings")
        non_blocking = _finding_list(review, "non_blocking_findings")
        resolution_status, resolution_problem = _resolution(root, plan, state, states, verdicts)
        items: list[str] = []
        if state.get("state") != "closed":
            items.append(f"task not closed (state: {state.get('state', 'planned')})")
        if resolution_problem:
            items.append(resolution_problem)
        if blocking and resolution_status != "resolved_by_followup":
            items.append("blocking review findings not addressed")
        if malformed_review:
            items.append("review.final.json is unreadable")
        for item in items:
            unresolved.append({"task_id": task_id, "item": item})
        test_commands, test_history = _test_summary(
            root, plan.plan_id, task_id, task.test_commands, state
        )
        summaries.append(
            {
                "task_id": task_id,
                "implementation": {"profile": state.get("implementation_profile") or route.implementation_profile, "model": state.get("implementation_model") or route.implementation_model},
                "reviewer": {"profile": state.get("reviewer_profile") or route.reviewer_profile, "model": state.get("reviewer_model") or route.reviewer_model},
                "implementation_commit": state.get("implementation_commit"),
                "verdict": verdicts[task_id], "review_verdict": verdicts[task_id],
                "blocking_findings": blocking, "non_blocking_findings": non_blocking,
                "merge_commit": state.get("merge_commit"),
                "resolves_tasks": state.get("resolves_tasks", []) if isinstance(state.get("resolves_tasks", []), list) else [],
                "resolved_by": state.get("resolved_by"), "closure_reason": state.get("closure_reason"),
                "resolution_status": resolution_status, "current_unresolved": items,
                "historical_blocking_findings": historical_blocking,
                "historical_non_blocking_findings": historical_non_blocking,
                "test_commands": test_commands,
                "current_test_outcome": test_commands,
                "test_history": test_history,
                "attempts": state.get("attempts", 0),
                "max_attempts": task.max_attempts,
                "retry_available": int(state.get("attempts", 0)) < task.max_attempts and state.get("state") != "closed",
                "provider_failure_categories": _categories(root, plan.plan_id, task_id, state),
                "human_interventions": state.get("human_interventions", []) if isinstance(state.get("human_interventions", []), list) else [],
                "worktree_path": state.get("worktree"),
                "state": state.get("state", "planned"),
                "unresolved_items": items,
            }
        )
    return {"plan_id": plan.plan_id, "plan_title": plan.title, "tasks": summaries, "unresolved_items": unresolved}


def _markdown(summary: dict[str, Any]) -> str:
    lines = [f"# Completion summary: {summary['plan_id']}", "", f"{summary['plan_title']}", "", "## Tasks", ""]
    for task in summary["tasks"]:
        lines.append(f"### {task['task_id']} — {task['state']}")
        lines.append("")
        lines.append(f"- Implementation: {task['implementation']['profile']} ({task['implementation']['model']})")
        lines.append(f"- Reviewer: {task['reviewer']['profile']} ({task['reviewer']['model']})")
        lines.append(f"- Verdict: {task['verdict'] or 'none'}")
        lines.append(f"- Attempts: {task['attempts']}/{task['max_attempts']}; retry available: {str(task['retry_available']).lower()}")
        lines.append(f"- Implementation commit: {task['implementation_commit'] or 'none'}")
        lines.append(f"- Merge commit: {task['merge_commit'] or 'none'}")
        lines.append(f"- Resolves tasks: {_display(task['resolves_tasks'])}")
        lines.append(f"- Resolved by: {task['resolved_by'] or 'none'}")
        lines.append(f"- Closure reason: {task['closure_reason'] or 'none'}")
        lines.append(f"- Resolution status: {task['resolution_status']}")
        lines.append(f"- Current unresolved: {_display(task['current_unresolved'])}")
        lines.append(f"- Historical blocking findings: {_display(task['historical_blocking_findings'])}")
        lines.append(f"- Historical non-blocking findings: {_display(task['historical_non_blocking_findings'])}")
        lines.append(f"- Current test outcome: {_display(task['current_test_outcome'])}")
        lines.append(f"- Test history: {_display(task['test_history'])}")
        lines.append(f"- Provider failure categories: {_display(task['provider_failure_categories'])}")
        lines.append(f"- Human interventions: {_display(task['human_interventions'])}")
        lines.append("")
    lines.extend(["## Plan unresolved items", ""])
    lines.extend(f"- {item['task_id']}: {item['item']}" for item in summary["unresolved_items"])
    if not summary["unresolved_items"]:
        lines.append("- None")
    return "\n".join(lines) + "\n"


def _display(value: Any) -> str:
    if value in (None, [], {}):
        return "none"
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _write_text_atomic(path: Path, text: str) -> None:
    target = _atomic_path(path)
    Path(_atomic_path(path.parent)).mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=_atomic_path(path.parent), prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        _replace_text_atomic(temporary_name, target)
    except BaseException:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def _replace_text_atomic(source: str, target: str) -> None:
    """Markdown-only replacement seam; JSON uses results.write_json_atomic."""
    os.replace(source, target)


def _atomic_path(path: Path) -> str:
    """Use Windows extended paths for the long worktree locations used by the harness."""
    value = str(path.resolve())
    return f"\\\\?\\{value}" if os.name == "nt" and not value.startswith("\\\\?\\") else value


def write_completion_summary(root: Path, plan: PlanSpec) -> tuple[Path, Path]:
    """Atomically write JSON and Markdown views, returning their paths."""
    root = root.resolve()
    summary = build_completion_summary(root, plan)
    directory = root / ".orchestrator" / "summaries" / plan.plan_id
    Path(_atomic_path(directory)).mkdir(parents=True, exist_ok=True)
    json_path = directory / "completion-summary.json"
    markdown_path = directory / "completion-summary.md"
    write_json_atomic(_atomic_path(json_path), summary)
    _write_text_atomic(markdown_path, _markdown(summary))
    return json_path, markdown_path
