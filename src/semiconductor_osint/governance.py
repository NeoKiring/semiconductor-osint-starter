from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_KEY = re.compile(r"^([A-Za-z0-9_-]+):(?:\s*(.*))?$")


def _scalar(value: str) -> Any:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1]
    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if lowered in {"null", "~"}:
        return None
    try:
        return int(value)
    except ValueError:
        return value


@dataclass(frozen=True)
class ParsedYamlSubset:
    scalars: dict[tuple[str, ...], Any]
    lists: dict[tuple[str, ...], list[Any]]

    def get(self, *path: str, default: Any = None) -> Any:
        return self.scalars.get(tuple(path), default)

    def get_list(self, *path: str) -> list[Any]:
        return list(self.lists.get(tuple(path), []))


def parse_yaml_subset(path: Path) -> ParsedYamlSubset:
    """Parse the restricted YAML subset used by governance contracts."""
    scalars: dict[tuple[str, ...], Any] = {}
    lists: dict[tuple[str, ...], list[Any]] = {}
    stack: list[tuple[int, tuple[str, ...]]] = []

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        content = raw_line.strip()

        while stack and stack[-1][0] >= indent:
            stack.pop()

        if content.startswith("- "):
            if stack:
                lists.setdefault(stack[-1][1], []).append(_scalar(content[2:]))
            continue

        match = _KEY.match(content)
        if not match:
            continue
        key, value = match.groups()
        parent = stack[-1][1] if stack else ()
        current = parent + (key,)
        if value is None or value == "":
            stack.append((indent, current))
        else:
            scalars[current] = _scalar(value)

    return ParsedYamlSubset(scalars=scalars, lists=lists)


@dataclass(frozen=True)
class TaskPolicyResult:
    task_id: str
    declared_tier: str | None
    required_tier: str
    authorization_mode: str | None
    authorization_state: str | None
    executable_without_human: bool
    triggers: tuple[str, ...]
    errors: tuple[str, ...]
    warnings: tuple[str, ...]


def load_risk_policy(root: Path) -> dict[str, Any]:
    return json.loads((root / "governance/risk_policy.json").read_text(encoding="utf-8"))


def _required_tier(parsed: ParsedYamlSubset, policy: dict[str, Any]) -> tuple[str, list[str]]:
    triggers: list[str] = []

    for key in policy["r3_boolean_triggers"]:
        if parsed.get("risk_factors", key, default=False) is True:
            triggers.append(key)
    if triggers:
        return "R3", triggers

    for key in policy["r2_boolean_triggers"]:
        if parsed.get("risk_factors", key, default=False) is True:
            triggers.append(key)

    for key, condition in policy["r2_value_triggers"].items():
        value = parsed.get("risk_factors", key)
        if isinstance(condition, list):
            if value in condition:
                triggers.append(f"{key}={value}")
        elif isinstance(condition, dict) and "gt" in condition:
            try:
                if int(value or 0) > int(condition["gt"]):
                    triggers.append(f"{key}>{condition['gt']}")
            except (TypeError, ValueError):
                triggers.append(f"{key}=invalid")

    return ("R2" if triggers else "R0"), triggers


def validate_task_contract(path: Path, policy: dict[str, Any]) -> TaskPolicyResult:
    parsed = parse_yaml_subset(path)
    text = path.read_text(encoding="utf-8")
    task_id = str(parsed.get("task_id", default=path.stem))
    declared = parsed.get("risk", "tier")
    mode = parsed.get("authorization", "mode")
    state = parsed.get("authorization", "state")
    required, triggers = _required_tier(parsed, policy)

    errors: list[str] = []
    warnings: list[str] = []

    if "state.approval" in text or re.search(r"^\s+approval:\s", text, flags=re.MULTILINE):
        errors.append("Legacy per-task approval field is prohibited.")

    known = policy["risk_tiers"]
    if declared not in known:
        errors.append(f"Unknown risk tier: {declared!r}.")
    elif mode not in known[declared]["authorization_modes"]:
        errors.append(f"Authorization mode {mode!r} is invalid for {declared}.")

    # R1 is permitted when no R2/R3 trigger exists. It represents bounded
    # engineering rather than a separate trigger category.
    if required == "R3" and declared != "R3":
        errors.append(f"R3 trigger is under-classified as {declared}: {', '.join(triggers)}.")
    elif required == "R2" and declared not in {"R2", "R3"}:
        errors.append(f"R2 trigger is under-classified as {declared}: {', '.join(triggers)}.")
    elif required == "R0" and declared == "R2" and policy.get("reject_unnecessary_r2", False):
        errors.append("Unnecessary R2 classification is prohibited; no R2 trigger was found.")

    executable = False
    if declared in {"R0", "R1"}:
        executable = mode == "ai_autonomous" and state == "authorized" and not errors
        if mode != "ai_autonomous" or state != "authorized":
            errors.append("R0/R1 must be AI-authorized.")
    elif declared == "R2":
        executable = mode == "human_approved" and state == "authorized" and not errors
        if not executable and not errors:
            warnings.append("R2 is valid but waits only for its narrow exception.")
    elif declared == "R3":
        if state not in {"denied", "prohibited"}:
            errors.append("R3 must be denied/prohibited.")

    return TaskPolicyResult(
        task_id=task_id,
        declared_tier=declared,
        required_tier=required,
        authorization_mode=mode,
        authorization_state=state,
        executable_without_human=executable and declared in {"R0", "R1"},
        triggers=tuple(triggers),
        errors=tuple(errors),
        warnings=tuple(warnings),
    )


def validate_all_tasks(root: Path) -> list[TaskPolicyResult]:
    policy = load_risk_policy(root)
    return [
        validate_task_contract(path, policy)
        for path in sorted((root / "contracts/tasks").glob("*.yaml"))
    ]
