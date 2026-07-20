from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from semiconductor_osint.orchestration.models import TaskRuntimeState
from semiconductor_osint.orchestration.state import StateStore, _io_path

ROOT = Path(__file__).resolve().parents[2]


class TaskStateSchemaTests(unittest.TestCase):
    def test_bare_state_uses_version_2_defaults(self) -> None:
        state = TaskRuntimeState(task_id="TASK-new")

        self.assertEqual(state.state_schema_version, "2")
        self.assertEqual(state.state, "planned")
        self.assertEqual(state.resolves_tasks, [])
        self.assertIsNone(state.process)
        self.assertEqual(TaskRuntimeState("TASK-positional", "closed").state, "closed")

    def test_resolution_fields_round_trip_in_japanese_path(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "日本語の作業場所"
            state = TaskRuntimeState(
                task_id="TASK-0104-schema-baseline",
                state="closed",
                resolved_by="TASK-0105-schema-baseline-personal-data-fix",
                closure_reason="resolved_by_successor",
                process={"pid": 42, "started_at": "2026-07-19T00:00:00Z"},
            )
            store = StateStore(root, "PLAN-0001")

            store.save(state)

            self.assertEqual(store.load(state.task_id), state)
            _io_path(store.task_path(state.task_id)).unlink()

    def test_legacy_and_unknown_fields_load_without_changing_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            store = StateStore(root, "PLAN-0001")
            path = store.task_path("TASK-0104-schema-baseline")
            legacy = {
                "task_id": "TASK-0104-schema-baseline",
                "state": "failed",
                "errors": ["A long legacy error: " + ("x" * 4096)],
                "future_field": {"keep": True},
            }
            original = json.dumps(legacy, ensure_ascii=False, indent=2)
            _io_path(path).write_text(original, encoding="utf-8")

            loaded = store.load(legacy["task_id"])

            self.assertEqual(loaded.state_schema_version, "1")
            self.assertEqual(loaded.errors, legacy["errors"])
            self.assertEqual(_io_path(path).read_text(encoding="utf-8"), original)
            _io_path(path).unlink()

    def test_version_2_schema_accepts_saved_state(self) -> None:
        schema = json.loads((ROOT / "schemas/task-state.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        state = TaskRuntimeState(
            task_id="TASK-0105-schema-baseline-personal-data-fix",
            resolves_tasks=["TASK-0104-schema-baseline"],
        )

        Draft202012Validator(schema).validate(state.to_dict())


if __name__ == "__main__":
    unittest.main()
