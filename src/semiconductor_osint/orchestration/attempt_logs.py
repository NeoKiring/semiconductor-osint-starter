"""Attempt-scoped log path allocation and legacy log discovery."""

from __future__ import annotations

import os
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

_ATTEMPT_DIRECTORY = re.compile(r"^attempt-(\d+)$")
_STAGES = ("implementation", "review")
_LEGACY_FILENAMES = tuple(
    f"{stage}.{suffix}"
    for stage in _STAGES
    for suffix in ("stdout.log", "stderr.log", "final.json")
)


@dataclass(frozen=True)
class StageLogPaths:
    """The three files produced by one agent stage."""

    stdout: Path
    stderr: Path
    final: Path

    def as_tuple(self) -> tuple[Path, Path, Path]:
        return self.stdout, self.stderr, self.final


@dataclass(frozen=True)
class LogAttempt:
    """An immutable view of one attempt's files."""

    directory: Path
    number: int | None
    files: tuple[Path, ...]
    legacy: bool = False

    def stage(self, stage: str) -> StageLogPaths:
        return stage_log_paths(self.directory, stage)


def stage_log_paths(attempt_directory: str | os.PathLike[str], stage: str) -> StageLogPaths:
    """Return the conventional paths for *stage* without creating any files."""

    if stage not in _STAGES:
        raise ValueError(f"unsupported log stage: {stage!r}")
    directory = Path(attempt_directory)
    return StageLogPaths(
        stdout=directory / f"{stage}.stdout.log",
        stderr=directory / f"{stage}.stderr.log",
        final=directory / f"{stage}.final.json",
    )


def _attempt_number(path: Path) -> int | None:
    match = _ATTEMPT_DIRECTORY.fullmatch(path.name)
    if match is None or not path.is_dir():
        return None
    return int(match.group(1))


def allocate_attempt_directory(task_log_directory: str | os.PathLike[str]) -> Path:
    """Create and return the next monotonic ``attempt-NNN`` directory.

    ``mkdir(exist_ok=False)`` makes allocation safe if multiple local workers
    race: the loser rescans and allocates a later directory.  Nothing already
    present in the task log directory is opened for writing.
    """

    task_directory = Path(task_log_directory)
    task_directory.mkdir(parents=True, exist_ok=True)
    while True:
        numbers = (
            number
            for child in task_directory.iterdir()
            if (number := _attempt_number(child)) is not None
        )
        next_number = max(numbers, default=0) + 1
        candidate = task_directory / f"attempt-{next_number:03d}"
        try:
            candidate.mkdir()
        except FileExistsError:
            continue
        return candidate


def deduplicate_log_paths(
    paths: Iterable[str | os.PathLike[str]],
    additions: Iterable[str | os.PathLike[str]] = (),
) -> list[str]:
    """Return first-seen paths in order, without mutating either input."""

    result: list[str] = []
    seen: set[str] = set()
    for path in (*tuple(paths), *tuple(additions)):
        value = os.fspath(path)
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result


def enumerate_log_attempts(task_log_directory: str | os.PathLike[str]) -> tuple[LogAttempt, ...]:
    """Enumerate legacy flat logs followed by numbered attempt directories.

    Only files that exist are exposed.  Discovery is read-only and works when
    the task log directory itself has not yet been created.
    """

    task_directory = Path(task_log_directory)
    if not task_directory.is_dir():
        return ()

    attempts: list[LogAttempt] = []
    legacy_files = tuple(
        path for name in _LEGACY_FILENAMES if (path := task_directory / name).is_file()
    )
    if legacy_files:
        attempts.append(LogAttempt(task_directory, None, legacy_files, legacy=True))

    numbered = sorted(
        (
            (number, child)
            for child in task_directory.iterdir()
            if (number := _attempt_number(child)) is not None
        ),
        key=lambda item: item[0],
    )
    for number, directory in numbered:
        files = tuple(
            path for name in _LEGACY_FILENAMES if (path := directory / name).is_file()
        )
        attempts.append(LogAttempt(directory, number, files))
    return tuple(attempts)


# A concise alias for callers that already have a per-task log directory.
enumerate_attempts = enumerate_log_attempts
