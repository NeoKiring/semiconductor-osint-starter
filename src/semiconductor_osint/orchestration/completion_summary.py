"""Deterministic, read-only plan completion summaries."""

from __future__ import annotations

import json
import os
import tempfile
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


def _review(root: Path, plan_id: str, task_id: str) -> tuple[dict[str, Any] | None, bool]:
    """Return the newest readable review result and whether a result was malformed."""
    malformed = False
    found: dict[str, Any] | None = None
    for attempt in enumerate_log_attempts(root / ".orchestrator" / "logs" / plan_id / task_id):
        path = attempt.stage("review").final
        if not path.is_file():
            continue
        value = _read_object(path)
        if value is None:
            malformed = True
        else:
            found = value
    return found, malformed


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


def build_completion_summary(root: Path, plan: PlanSpec) -> dict[str, Any]:
    """Build a stable summary without creating files or executing agents."""
    tasks = load_tasks(root, plan)
    routing = load_routing(root)
    summaries: list[dict[str, Any]] = []
    unresolved: list[dict[str, str]] = []
    for task_id in plan.task_ids:
        task = tasks[task_id]
        state = _state(root, plan.plan_id, task_id)
        route = route_task(task, routing)
        review, malformed_review = _review(root, plan.plan_id, task_id)
        findings = review or {}
        items: list[str] = []
        if state.get("state") != "closed":
            items.append(f"task not closed (state: {state.get('state', 'planned')})")
        if findings.get("blocking_findings"):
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
                "implementation": {"profile": state.get("implementation_profile") or route.implementation_profile, "model": route.implementation_model},
                "reviewer": {"profile": state.get("reviewer_profile") or route.reviewer_profile, "model": route.reviewer_model},
                "implementation_commit": state.get("implementation_commit"),
                "review_verdict": state.get("verdict") or findings.get("verdict"),
                "blocking_findings": findings.get("blocking_findings", []) if isinstance(findings.get("blocking_findings", []), list) else [],
                "non_blocking_findings": findings.get("non_blocking_findings", []) if isinstance(findings.get("non_blocking_findings", []), list) else [],
                "merge_commit": state.get("merge_commit"),
                "test_commands": test_commands,
                "test_history": test_history,
                "attempts": state.get("attempts", 0),
                "max_attempts": task.max_attempts,
                "retry_available": int(state.get("attempts", 0)) < task.max_attempts and state.get("state") != "closed",
                "provider_failure_categories": _categories(root, plan.plan_id, task_id, state),
                "human_interventions": [],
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
        lines.append(f"- Review: {task['reviewer']['profile']} ({task['reviewer']['model']}); verdict: {task['review_verdict'] or 'none'}")
        lines.append(f"- Attempts: {task['attempts']}/{task['max_attempts']}; retry available: {str(task['retry_available']).lower()}")
        lines.append(f"- Unresolved: {', '.join(task['unresolved_items']) or 'none'}")
        lines.append("")
    lines.extend(["## Plan unresolved items", ""])
    lines.extend(f"- {item['task_id']}: {item['item']}" for item in summary["unresolved_items"])
    if not summary["unresolved_items"]:
        lines.append("- None")
    return "\n".join(lines) + "\n"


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
