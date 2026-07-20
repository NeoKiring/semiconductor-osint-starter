from __future__ import annotations

import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from scripts.migrate_orchestrator_state import migrate_plan
from semiconductor_osint.orchestration.state_migration import migrate_task_state


class TaskStateMigrationTests(unittest.TestCase):
    def test_migration_is_pure_and_idempotent(self) -> None:
        legacy = {
            "task_id": "TASK-0104-schema-baseline",
            "state": "closed",
            "errors": ["legacy detail"],
            "extension": {"items": [1]},
        }
        untouched = json.loads(json.dumps(legacy))

        migrated = migrate_task_state(legacy)

        self.assertEqual(legacy, untouched)
        self.assertIsNot(migrated, legacy)
        self.assertEqual(migrated["state_schema_version"], "2")
        self.assertEqual(migrated["resolves_tasks"], [])
        self.assertEqual(migrate_task_state(migrated), migrated)

    def test_dry_run_reports_changes_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = self._write_state(root, "PLAN-0001", "TASK-0104", {"task_id": "TASK-0104"})
            before = path.read_bytes()
            output = StringIO()

            with redirect_stdout(output):
                changed = migrate_plan(root, "PLAN-0001", dry_run=True)

            self.assertEqual(changed, [path])
            self.assertIn("would migrate", output.getvalue())
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(list(path.parent.glob("*.tmp")), [])

    def test_real_run_targets_one_plan_and_repeated_run_is_a_noop(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "日本語"
            target = self._write_state(root, "PLAN-0001", "TASK-0104", {"task_id": "TASK-0104"})
            other = self._write_state(root, "PLAN-0002", "TASK-0201", {"task_id": "TASK-0201"})
            other_before = other.read_bytes()

            first = migrate_plan(root, "PLAN-0001")
            first_bytes = target.read_bytes()
            second = migrate_plan(root, "PLAN-0001")

            self.assertEqual(first, [target])
            self.assertEqual(second, [])
            self.assertEqual(target.read_bytes(), first_bytes)
            self.assertEqual(json.loads(first_bytes)["state_schema_version"], "2")
            self.assertEqual(other.read_bytes(), other_before)

    @staticmethod
    def _write_state(root: Path, plan: str, task: str, document: dict[str, object]) -> Path:
        path = root / ".orchestrator" / "state" / plan / f"{task}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
        return path


if __name__ == "__main__":
    unittest.main()
