from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from semiconductor_osint.orchestration.attempt_logs import (
    allocate_attempt_directory,
    deduplicate_log_paths,
    enumerate_log_attempts,
    stage_log_paths,
)


class AttemptLogsTests(unittest.TestCase):
    def test_allocation_is_monotonic_and_does_not_overwrite_prior_logs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            task_logs = Path(temporary) / "タスクのログ"
            first = allocate_attempt_directory(task_logs)
            prior_log = stage_log_paths(first, "implementation").stdout
            prior_log.write_text("keep me", encoding="utf-8")

            second = allocate_attempt_directory(task_logs)

            self.assertEqual(first.name, "attempt-001")
            self.assertEqual(second.name, "attempt-002")
            self.assertEqual(prior_log.read_text(encoding="utf-8"), "keep me")
            self.assertEqual(list(second.iterdir()), [])

    def test_allocation_uses_largest_existing_number(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            task_logs = Path(temporary)
            (task_logs / "attempt-004").mkdir()
            (task_logs / "attempt-002").mkdir()

            allocated = allocate_attempt_directory(task_logs)

            self.assertEqual(allocated.name, "attempt-005")

    def test_deduplication_preserves_order_without_mutating_inputs(self) -> None:
        existing = ["a.log", "b.log", "a.log"]
        additions = [Path("b.log"), Path("c.log")]

        result = deduplicate_log_paths(existing, additions)

        self.assertEqual(result, ["a.log", "b.log", "c.log"])
        self.assertEqual(existing, ["a.log", "b.log", "a.log"])
        self.assertEqual(additions, [Path("b.log"), Path("c.log")])

    def test_legacy_flat_logs_are_exposed_without_being_modified(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            task_logs = Path(temporary)
            implementation = task_logs / "implementation.stdout.log"
            review = task_logs / "review.final.json"
            implementation.write_text("old output", encoding="utf-8")
            review.write_text('{"verdict": "approved"}', encoding="utf-8")

            attempts = enumerate_log_attempts(task_logs)

            self.assertEqual(len(attempts), 1)
            self.assertTrue(attempts[0].legacy)
            self.assertIsNone(attempts[0].number)
            self.assertEqual(attempts[0].files, (implementation, review))
            self.assertEqual(implementation.read_text(encoding="utf-8"), "old output")

    def test_numbered_attempts_are_enumerated_numerically(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            task_logs = Path(temporary)
            for name in ("attempt-010", "attempt-002"):
                directory = task_logs / name
                directory.mkdir()
                (directory / "implementation.stderr.log").write_text(name, encoding="utf-8")

            attempts = enumerate_log_attempts(task_logs)

            self.assertEqual([attempt.number for attempt in attempts], [2, 10])


if __name__ == "__main__":
    unittest.main()
