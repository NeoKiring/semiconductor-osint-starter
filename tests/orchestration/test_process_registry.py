from __future__ import annotations

import json
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from semiconductor_osint.orchestration.process_registry import (
    ProcessDescriptor,
    detect_stale,
    fingerprint_command,
    persist_descriptor,
    update_heartbeat,
)

NOW = datetime(2026, 7, 19, 12, 0, tzinfo=UTC)


class FakeProvider:
    def __init__(
        self, alive: bool = True, start: str | None = "start", command: str | None = "worker"
    ) -> None:
        self.alive = alive
        self.start = start
        self.command = command

    def is_alive(self, pid: int) -> bool:
        return self.alive

    def start_time(self, pid: int) -> str | None:
        return self.start

    def command_line(self, pid: int) -> str | None:
        return self.command


def descriptor(**changes: object) -> ProcessDescriptor:
    values: dict[str, object] = {
        "pid": 123,
        "process_start_time": "start",
        "host": "host",
        "stage": "implementation",
        "command_fingerprint": fingerprint_command("worker"),
        "heartbeat_at": (NOW - timedelta(seconds=30)).isoformat(),
        "agent_kind": "cli_agent",
    }
    values.update(changes)
    return ProcessDescriptor.from_dict(values)


class ProcessRegistryTests(unittest.TestCase):
    def test_dead_pid_is_stale(self) -> None:
        result = detect_stale(
            descriptor(), timedelta(minutes=5), FakeProvider(alive=False), now=NOW
        )
        self.assertTrue(result.stale)
        self.assertIn("pid_not_alive", result.reasons)

    def test_pid_reuse_and_command_mismatch_are_stale(self) -> None:
        reused = detect_stale(
            descriptor(), timedelta(minutes=5), FakeProvider(start="new"), now=NOW
        )
        wrong_command = detect_stale(
            descriptor(), timedelta(minutes=5), FakeProvider(command="other"), now=NOW
        )
        self.assertIn("pid_reused", reused.reasons)
        self.assertIn("command_mismatch", wrong_command.reasons)

    def test_heartbeat_expiry_and_fresh_heartbeat(self) -> None:
        expired = detect_stale(
            descriptor(heartbeat_at=(NOW - timedelta(minutes=6)).isoformat()),
            timedelta(minutes=5),
            FakeProvider(),
            now=NOW,
        )
        fresh_descriptor = update_heartbeat(descriptor(), NOW - timedelta(minutes=1))
        fresh = detect_stale(fresh_descriptor, timedelta(minutes=5), FakeProvider(), now=NOW)
        self.assertTrue(expired.stale)
        self.assertIn("heartbeat_expired", expired.reasons)
        self.assertFalse(fresh.stale)
        self.assertNotEqual(fresh_descriptor, descriptor())

    def test_desktop_app_is_never_a_cli_worker(self) -> None:
        result = detect_stale(
            descriptor(agent_kind="desktop_app"), timedelta(minutes=5), FakeProvider(), now=NOW
        )
        self.assertFalse(result.is_cli_agent_worker)
        self.assertFalse(result.stale)

    def test_descriptor_round_trip_and_atomic_persistence_in_japanese_path(self) -> None:
        original = descriptor()
        self.assertEqual(ProcessDescriptor.from_dict(original.to_dict()), original)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "日本語" / "process.json"
            persist_descriptor(path, original)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), original.to_dict())


if __name__ == "__main__":
    unittest.main()
