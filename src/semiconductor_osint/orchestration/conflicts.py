from __future__ import annotations

from pathlib import PurePosixPath
import re

_GLOB = re.compile(r"[*?[{]")


def normalize(pattern: str) -> str:
    return pattern.replace("\\", "/").strip("./")


def fixed_prefix(pattern: str) -> str:
    value = normalize(pattern)
    match = _GLOB.search(value)
    if match:
        value = value[: match.start()]
    return value.rstrip("/")


def path_patterns_overlap(left: str, right: str) -> bool:
    a, b = fixed_prefix(left), fixed_prefix(right)
    if not a or not b:
        return True
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def task_paths_conflict(left: tuple[str, ...], right: tuple[str, ...]) -> bool:
    return any(path_patterns_overlap(a, b) for a in left for b in right)


def serialized_path_resources(paths: tuple[str, ...], serialized: list[str]) -> set[str]:
    resources: set[str] = set()
    for path in paths:
        for rule in serialized:
            if path_patterns_overlap(path, rule):
                resources.add(f"serialized-path:{fixed_prefix(rule)}")
    return resources
