from __future__ import annotations

import json
from pathlib import Path

from .models import Route, TaskSpec


class RoutingError(ValueError):
    pass


def load_routing(root: Path) -> dict:
    return json.loads((root / "governance/model_routing.json").read_text(encoding="utf-8"))


def _auto_profile(task: TaskSpec, policy: dict) -> str:
    for rule in policy["auto_rules"]:
        if task.task_type in rule["task_types"]:
            return rule["route"]
    if task.complexity == "high":
        return "codex-sol-implementer"
    return "codex-terra-implementer"


def route_task(task: TaskSpec, policy: dict) -> Route:
    impl = task.requested_profile
    if impl == "auto":
        impl = _auto_profile(task, policy)
    profiles = policy["profiles"]
    if impl not in profiles:
        raise RoutingError(f"Unknown implementation profile {impl!r} for {task.task_id}")
    impl_cfg = profiles[impl]
    if impl_cfg["mode"] != "implementation":
        raise RoutingError(f"Profile {impl!r} is not an implementation profile")

    reviewer = task.requested_reviewer_profile
    if reviewer == "auto":
        reviewer = policy["review_rules"].get(impl)
    if reviewer not in profiles:
        raise RoutingError(f"Unknown reviewer profile {reviewer!r} for {task.task_id}")
    review_cfg = profiles[reviewer]
    if review_cfg["mode"] != "review":
        raise RoutingError(f"Profile {reviewer!r} is not a review profile")
    if impl_cfg["provider"] == review_cfg["provider"]:
        raise RoutingError(
            f"Review independence violation for {task.task_id}: "
            f"{impl_cfg['provider']} implements and reviews"
        )
    return Route(
        implementation_profile=impl,
        reviewer_profile=reviewer,
        implementation_provider=impl_cfg["provider"],
        reviewer_provider=review_cfg["provider"],
        implementation_backend=impl_cfg["backend"],
        reviewer_backend=review_cfg["backend"],
        implementation_model=impl_cfg["model"],
        reviewer_model=review_cfg["model"],
    )
