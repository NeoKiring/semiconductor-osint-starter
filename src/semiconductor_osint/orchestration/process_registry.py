"""Safe, injectable detection of stale orchestration agent processes.

This module deliberately only reports process state.  The scheduler decides
what, if anything, should happen after receiving a stale result.
"""

from __future__ import annotations

import ctypes
import hashlib
import os
import socket
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal, Protocol

from .results import write_json_atomic

AgentKind = Literal["cli_agent", "desktop_app"]


class ProcessInfoProvider(Protocol):
    """The small process-inspection surface needed for stale detection."""

    def is_alive(self, pid: int) -> bool: ...

    def start_time(self, pid: int) -> str | None: ...

    def command_line(self, pid: int) -> str | None: ...


@dataclass(frozen=True)
class ProcessDescriptor:
    """The immutable process metadata stored in ``TaskRuntimeState.process``."""

    pid: int
    process_start_time: str
    host: str
    stage: str
    command_fingerprint: str
    heartbeat_at: str
    agent_kind: AgentKind

    def __post_init__(self) -> None:
        if self.pid < 1:
            raise ValueError("pid must be positive")
        if self.agent_kind not in ("cli_agent", "desktop_app"):
            raise ValueError("agent_kind must be cli_agent or desktop_app")

    def to_dict(self) -> dict[str, str | int]:
        return {
            "pid": self.pid,
            "process_start_time": self.process_start_time,
            "host": self.host,
            "stage": self.stage,
            "command_fingerprint": self.command_fingerprint,
            "heartbeat_at": self.heartbeat_at,
            "agent_kind": self.agent_kind,
        }

    @classmethod
    def from_dict(cls, value: dict[str, object]) -> ProcessDescriptor:
        pid = value["pid"]
        if not isinstance(pid, int) or isinstance(pid, bool):
            raise ValueError("pid must be an integer")
        return cls(
            pid=pid,
            process_start_time=str(value["process_start_time"]),
            host=str(value["host"]),
            stage=str(value["stage"]),
            command_fingerprint=str(value["command_fingerprint"]),
            heartbeat_at=str(value["heartbeat_at"]),
            agent_kind=str(value["agent_kind"]),  # type: ignore[arg-type]
        )

    def with_heartbeat(self, heartbeat_at: str | datetime) -> ProcessDescriptor:
        """Return a copy with a new heartbeat, leaving this object unchanged."""

        return replace(self, heartbeat_at=_timestamp(heartbeat_at))


@dataclass(frozen=True)
class StaleProcessResult:
    descriptor: ProcessDescriptor
    stale: bool
    reasons: tuple[str, ...] = ()

    @property
    def is_cli_agent_worker(self) -> bool:
        """Only explicitly registered CLI agents can be treated as workers."""

        return self.descriptor.agent_kind == "cli_agent"


def fingerprint_command(command_line: str) -> str:
    """Return the stable SHA-256 fingerprint used for a command line."""

    return hashlib.sha256(command_line.encode("utf-8")).hexdigest()


def update_heartbeat(
    descriptor: ProcessDescriptor, heartbeat_at: str | datetime
) -> ProcessDescriptor:
    """Create a descriptor with an updated heartbeat."""

    return descriptor.with_heartbeat(heartbeat_at)


def persist_descriptor(path: str | os.PathLike[str], descriptor: ProcessDescriptor) -> None:
    """Atomically persist the descriptor in the same dict form as task state."""

    write_json_atomic(path, descriptor.to_dict())


def detect_stale(
    descriptor: ProcessDescriptor,
    ttl: timedelta,
    provider: ProcessInfoProvider | None = None,
    *,
    now: datetime | None = None,
) -> StaleProcessResult:
    """Classify a registered process without controlling or modifying it."""

    if ttl < timedelta(0):
        raise ValueError("ttl must not be negative")
    inspection = provider or StdlibProcessInfoProvider()
    current_time = now or datetime.now(UTC)
    reasons: list[str] = []

    if not inspection.is_alive(descriptor.pid):
        reasons.append("pid_not_alive")
    else:
        observed_start = inspection.start_time(descriptor.pid)
        if observed_start is not None and observed_start != descriptor.process_start_time:
            reasons.append("pid_reused")
        observed_command = inspection.command_line(descriptor.pid)
        if observed_command is not None and not _command_matches(
            observed_command, descriptor.command_fingerprint
        ):
            reasons.append("command_mismatch")

    if current_time - _parse_timestamp(descriptor.heartbeat_at) > ttl:
        reasons.append("heartbeat_expired")
    return StaleProcessResult(descriptor=descriptor, stale=bool(reasons), reasons=tuple(reasons))


class StdlibProcessInfoProvider:
    """Best-effort local process inspection using only the Python standard library."""

    def is_alive(self, pid: int) -> bool:
        if os.name == "nt":
            handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            if not handle:
                return False
            ctypes.windll.kernel32.CloseHandle(handle)
            return True
        return Path("/proc").joinpath(str(pid)).is_dir()

    def start_time(self, pid: int) -> str | None:
        if os.name != "nt":
            return None
        handle = ctypes.windll.kernel32.OpenProcess(0x0400, False, pid)
        if not handle:
            return None
        try:
            creation = _FileTime()
            exit_time = _FileTime()
            kernel = _FileTime()
            user = _FileTime()
            if not ctypes.windll.kernel32.GetProcessTimes(
                handle,
                ctypes.byref(creation),
                ctypes.byref(exit_time),
                ctypes.byref(kernel),
                ctypes.byref(user),
            ):
                return None
            ticks = (creation.high << 32) | creation.low
            return datetime.fromtimestamp((ticks / 10_000_000) - 11_644_473_600, tz=UTC).isoformat()
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)

    def command_line(self, pid: int) -> str | None:
        # There is no portable, stdlib-only Windows API for another process's
        # command line.  Unknown identity is intentionally not called stale.
        return None


class _FileTime(ctypes.Structure):
    _fields_ = [("low", ctypes.c_ulong), ("high", ctypes.c_ulong)]


def local_host() -> str:
    """Return the host name to record when registering a local process."""

    return socket.gethostname()


def _command_matches(observed_command: str, expected_fingerprint: str) -> bool:
    return (
        observed_command == expected_fingerprint
        or fingerprint_command(observed_command) == expected_fingerprint
    )


def _timestamp(value: str | datetime) -> str:
    return value if isinstance(value, str) else value.astimezone(UTC).isoformat()


def _parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamps must include a timezone")
    return parsed.astimezone(UTC)
