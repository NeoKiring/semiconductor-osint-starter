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


def _test_outcomes(commands: tuple[str, ...], state: dict[str, Any]) -> list[dict[str, str]]:
    errors = [str(item) for item in state.get("errors", [])]
    failed = next((item for item in errors if item.startswith("Task tests failed:")), "")
    result: list[dict[str, str]] = []
    for command in commands:
        if command and command in failed:
            outcome = "failed"
        elif failed:
            outcome = "unknown"
        elif state.get("implementation_commit"):
            outcome = "passed"
        else:
            outcome = "unknown"
        result.append({"command": command, "last_known_outcome": outcome})
    return result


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
                "test_commands": _test_outcomes(task.test_commands, state),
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
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=_atomic_path(path.parent), prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, _atomic_path(path))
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
    directory.mkdir(parents=True, exist_ok=True)
    json_path = directory / "completion-summary.json"
    markdown_path = directory / "completion-summary.md"
    write_json_atomic(_atomic_path(json_path), summary)
    _write_text_atomic(markdown_path, _markdown(summary))
    return json_path, markdown_path
