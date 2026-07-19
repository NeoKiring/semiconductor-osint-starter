from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from semiconductor_osint.governance import parse_yaml_subset


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    title: str
    priority: str
    depends_on: tuple[str, ...]
    writable_paths: tuple[str, ...]
    forbidden_paths: tuple[str, ...]
    exclusive_resources: tuple[str, ...]
    task_type: str
    complexity: str
    requested_profile: str
    requested_reviewer_profile: str
    timeout_seconds: int
    max_attempts: int
    test_commands: tuple[str, ...]
    contract_path: Path

    @classmethod
    def from_contract(cls, path: Path) -> "TaskSpec":
        y = parse_yaml_subset(path)
        return cls(
            task_id=str(y.get("task_id", default=path.stem)),
            title=str(y.get("title", default=path.stem)),
            priority=str(y.get("priority", default="P2")),
            depends_on=tuple(str(x) for x in y.get_list("dependencies", "depends_on")),
            writable_paths=tuple(str(x) for x in y.get_list("implementation", "writable_paths")),
            forbidden_paths=tuple(str(x) for x in y.get_list("implementation", "forbidden_paths")),
            exclusive_resources=tuple(str(x) for x in y.get_list("parallel", "exclusive_resources")),
            task_type=str(y.get("execution", "task_type", default="code")),
            complexity=str(y.get("execution", "complexity", default="medium")),
            requested_profile=str(y.get("execution", "profile", default="auto")),
            requested_reviewer_profile=str(y.get("execution", "reviewer_profile", default="auto")),
            timeout_seconds=int(y.get("execution", "timeout_seconds", default=3600)),
            max_attempts=int(y.get("execution", "max_attempts", default=2)),
            test_commands=tuple(str(x) for x in y.get_list("tests", "commands")),
            contract_path=path,
        )


@dataclass(frozen=True)
class PlanSpec:
    plan_id: str
    title: str
    base_ref: str
    integration_branch: str
    max_parallel: int
    task_ids: tuple[str, ...]
    integration_order: tuple[str, ...]
    path: Path

    @classmethod
    def load(cls, path: Path) -> "PlanSpec":
        raw = __import__("json").loads(path.read_text(encoding="utf-8"))
        return cls(
            plan_id=raw["plan_id"],
            title=raw.get("title", raw["plan_id"]),
            base_ref=raw.get("base_ref", "HEAD"),
            integration_branch=raw.get("integration_branch", f"ai/integration/{raw['plan_id'].lower()}"),
            max_parallel=int(raw.get("max_parallel", 3)),
            task_ids=tuple(raw["tasks"]),
            integration_order=tuple(raw.get("integration_order", raw["tasks"])),
            path=path,
        )


@dataclass(frozen=True)
class Route:
    implementation_profile: str
    reviewer_profile: str
    implementation_provider: str
    reviewer_provider: str
    implementation_backend: str
    reviewer_backend: str
    implementation_model: str
    reviewer_model: str


@dataclass
class TaskRuntimeState:
    task_id: str
    state: str = "planned"
    wave: int | None = None
    worktree: str | None = None
    branch: str | None = None
    base_commit: str | None = None
    implementation_profile: str | None = None
    reviewer_profile: str | None = None
    implementation_commit: str | None = None
    verdict: str | None = None
    attempts: int = 0
    errors: list[str] = field(default_factory=list)
    logs: list[str] = field(default_factory=list)
    state_schema_version: str = "2"
    resolves_tasks: list[str] = field(default_factory=list)
    supersedes_tasks: list[str] = field(default_factory=list)
    resolved_by: str | None = None
    superseded_by: str | None = None
    closure_reason: str | None = None
    stage: str | None = None
    last_error_category: str | None = None
    merge_commit: str | None = None
    process: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()
