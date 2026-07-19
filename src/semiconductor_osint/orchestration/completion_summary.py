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
from .results import write_json_atomic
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


def _verification_records(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Read explicit, attempt-scoped deterministic verification records.

    Runtime errors are deliberately excluded: they are cumulative and therefore
    cannot safely identify the result for the implementation currently recorded
    in state.  The reader accepts the historical field names used by harness
    state exports, but only records carrying an explicit outcome are usable.
    """
    raw_records: list[Any] = []
    for key in ("attempt_history", "attempt_records", "verification_records", "verifications"):
        value = state.get(key)
        if isinstance(value, list):
            raw_records.extend(value)
    result: list[dict[str, Any]] = []
    for position, value in enumerate(raw_records):
        if not isinstance(value, dict):
            continue
        outcomes = value.get("test_outcomes", value.get("tests"))
        status = value.get("verification_outcome", value.get("outcome", value.get("status")))
        if not isinstance(outcomes, (list, dict)) and not isinstance(status, (str, int, bool)):
            continue
        attempt = value.get("attempt", value.get("attempt_number"))
        result.append({
            "attempt": attempt if isinstance(attempt, int) and attempt > 0 else None,
            "implementation_commit": value.get("implementation_commit") if isinstance(value.get("implementation_commit"), str) else None,
            "outcomes": outcomes,
            "status": status,
            "position": position,
        })
    return result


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


def _test_summary(commands: tuple[str, ...], state: dict[str, Any]) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    records = _verification_records(state)
    current_attempt = state.get("current_attempt", state.get("attempt"))
    if not isinstance(current_attempt, int):
        current_attempt = state.get("attempts") if isinstance(state.get("attempts"), int) else None
    selected = next((record for record in reversed(records) if record["attempt"] == current_attempt), None)
    if selected is None and isinstance(state.get("implementation_commit"), str):
        selected = next((record for record in reversed(records) if record["implementation_commit"] == state["implementation_commit"]), None)
    if selected is None and records:
        selected = records[-1]
    history = [
        {
            "attempt": record["attempt"],
            "implementation_commit": record["implementation_commit"],
            "test_commands": _record_outcomes(commands, record),
        }
        for record in records
    ]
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
        test_commands, test_history = _test_summary(task.test_commands, state)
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
        os.replace(temporary_name, target)
    except BaseException:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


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
