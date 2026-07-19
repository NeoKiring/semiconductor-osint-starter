"""Pure transformations for versioned orchestrator task state documents."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any

VERSION_2_DEFAULTS: dict[str, Any] = {
    "resolves_tasks": [],
    "supersedes_tasks": [],
    "resolved_by": None,
    "superseded_by": None,
    "closure_reason": None,
    "stage": None,
    "last_error_category": None,
    "merge_commit": None,
    "process": None,
}


def migrate_task_state(document: Mapping[str, Any]) -> dict[str, Any]:
    """Return the version-2 representation of a task state document.

    The source mapping and all values reachable through it are left untouched.
    Unknown fields are retained so migration does not discard state written by a
    newer or locally extended orchestrator.
    """

    migrated = deepcopy(dict(document))
    if str(migrated.get("state_schema_version", "1")) == "2":
        return migrated

    for key, default in VERSION_2_DEFAULTS.items():
        migrated.setdefault(key, deepcopy(default))
    migrated["state_schema_version"] = "2"
    return migrated
