from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .conflicts import serialized_path_resources, task_paths_conflict
from .models import PlanSpec, TaskSpec
from .routing import load_routing, route_task


@dataclass(frozen=True)
class PlanIssue:
    severity: str
    message: str


def load_tasks(root: Path, plan: PlanSpec) -> dict[str, TaskSpec]:
    tasks: dict[str, TaskSpec] = {}
    for task_id in plan.task_ids:
        matches = list((root / "contracts/tasks").glob(f"{task_id}.yaml"))
        if not matches:
            raise FileNotFoundError(f"Task Contract not found for {task_id}")
        task = TaskSpec.from_contract(matches[0])
        if task.task_id != task_id:
            raise ValueError(f"Plan ID {task_id} != contract ID {task.task_id}")
        tasks[task_id] = task
    return tasks


def _cycle(tasks: dict[str, TaskSpec]) -> list[str] | None:
    visiting: set[str] = set()
    visited: set[str] = set()
    stack: list[str] = []

    def dfs(node: str) -> list[str] | None:
        if node in visiting:
            i = stack.index(node)
            return stack[i:] + [node]
        if node in visited:
            return None
        visiting.add(node)
        stack.append(node)
        for dep in tasks[node].depends_on:
            if dep in tasks:
                found = dfs(dep)
                if found:
                    return found
        stack.pop()
        visiting.remove(node)
        visited.add(node)
        return None

    for task_id in tasks:
        found = dfs(task_id)
        if found:
            return found
    return None


def validate_plan(root: Path, plan: PlanSpec, tasks: dict[str, TaskSpec]) -> list[PlanIssue]:
    issues: list[PlanIssue] = []
    for task in tasks.values():
        for dep in task.depends_on:
            if dep not in tasks:
                issues.append(PlanIssue("error", f"{task.task_id} depends on missing {dep}"))
        if not task.writable_paths:
            issues.append(PlanIssue("error", f"{task.task_id} has no writable_paths"))
    cycle = _cycle(tasks)
    if cycle:
        issues.append(PlanIssue("error", "Dependency cycle: " + " -> ".join(cycle)))
    if set(plan.integration_order) != set(plan.task_ids):
        issues.append(PlanIssue("error", "integration_order must contain every task exactly once"))

    routing = load_routing(root)
    for task in tasks.values():
        try:
            route_task(task, routing)
        except ValueError as exc:
            issues.append(PlanIssue("error", str(exc)))
    return issues


def _priority(task: TaskSpec) -> tuple[int, str]:
    mapping = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    return mapping.get(task.priority, 9), task.task_id


def build_waves(root: Path, plan: PlanSpec, tasks: dict[str, TaskSpec]) -> list[list[str]]:
    policy = __import__("json").loads((root / "orchestration/policy.json").read_text(encoding="utf-8"))
    serialized_rules = policy["serialized_paths"]
    remaining = set(tasks)
    completed: set[str] = set()
    waves: list[list[str]] = []

    while remaining:
        ready = [tasks[t] for t in remaining if set(tasks[t].depends_on) <= completed]
        ready.sort(key=_priority)
        if not ready:
            raise ValueError("No ready tasks; plan has a cycle or unresolved dependency")

        wave: list[TaskSpec] = []
        wave_resources: set[str] = set()
        for task in ready:
            task_resources = set(task.exclusive_resources)
            task_resources |= serialized_path_resources(task.writable_paths, serialized_rules)
            if task_resources & wave_resources:
                continue
            if any(task_paths_conflict(task.writable_paths, other.writable_paths) for other in wave):
                continue
            wave.append(task)
            wave_resources |= task_resources
            if len(wave) >= min(plan.max_parallel, policy["default_max_parallel"]):
                break

        if not wave:
            wave = [ready[0]]
        ids = [t.task_id for t in wave]
        waves.append(ids)
        completed.update(ids)
        remaining.difference_update(ids)
    return waves
