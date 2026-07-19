from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from semiconductor_osint.orchestration.completion_summary import (
    build_completion_summary,
    write_completion_summary,
)
from semiconductor_osint.orchestration.models import PlanSpec, TaskSpec


def task(root: Path) -> TaskSpec:
    return TaskSpec(
        task_id="TASK-TEST", title="summary", priority="P1", depends_on=(),
        writable_paths=(), forbidden_paths=(), exclusive_resources=(), task_type="code",
        complexity="medium", requested_profile="impl", requested_reviewer_profile="review",
        timeout_seconds=30, max_attempts=2, test_commands=("python -m unittest",),
        contract_path=root / "TASK-TEST.yaml",
    )


class CompletionSummaryTests(unittest.TestCase):
    def _plan(self, root: Path, plan_id: str = "PLAN-TEST") -> PlanSpec:
        return PlanSpec(plan_id, "test plan", "HEAD", "test", 1, ("TASK-TEST",), ("TASK-TEST",), root / "plan.json")

    def _summary(self, root: Path, plan_id: str = "PLAN-TEST") -> dict:
        route = SimpleNamespace(
            implementation_profile="impl", reviewer_profile="review",
            implementation_model="impl-model", reviewer_model="review-model",
        )
        with (
            patch("semiconductor_osint.orchestration.completion_summary.load_tasks", return_value={"TASK-TEST": task(root)}),
            patch("semiconductor_osint.orchestration.completion_summary.load_routing", return_value={}),
            patch("semiconductor_osint.orchestration.completion_summary.route_task", return_value=route),
        ):
            return build_completion_summary(root, self._plan(root, plan_id))

    def test_completed_state_contains_review_and_is_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            state = root / ".orchestrator/state/PLAN-TEST/TASK-TEST.json"
            state.parent.mkdir(parents=True)
            state.write_text(json.dumps({"task_id": "TASK-TEST", "state": "closed", "attempts": 1, "implementation_commit": "abc", "merge_commit": "def"}), encoding="utf-8")
            review = root / ".orchestrator/logs/PLAN-TEST/TASK-TEST/review.final.json"
            review.parent.mkdir(parents=True)
            review.write_text(json.dumps({"verdict": "approved", "blocking_findings": [], "non_blocking_findings": ["note"]}), encoding="utf-8")
            first = self._summary(root)
            second = self._summary(root)
            self.assertEqual(first, second)
            self.assertEqual(first["tasks"][0]["test_commands"][0]["last_known_outcome"], "passed")

    def test_legacy_flat_logs_are_read_without_mutation_and_nonclosed_is_unresolved(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            review = root / ".orchestrator/logs/PLAN-0001/TASK-TEST/review.final.json"
            review.parent.mkdir(parents=True)
            review.write_text(json.dumps({"verdict": "changes_required", "blocking_findings": ["fix"], "non_blocking_findings": []}), encoding="utf-8")
            before = review.read_bytes()
            summary = self._summary(root, "PLAN-0001")
            self.assertEqual(review.read_bytes(), before)
            self.assertIn("task not closed (state: planned)", summary["tasks"][0]["unresolved_items"])
            self.assertIn("blocking review findings not addressed", summary["tasks"][0]["unresolved_items"])

    def test_write_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".orchestrator" / "summaries" / "PLAN-TEST").mkdir(parents=True)
            route = SimpleNamespace(implementation_profile="impl", reviewer_profile="review", implementation_model="i", reviewer_model="r")
            with (
                patch("semiconductor_osint.orchestration.completion_summary.load_tasks", return_value={"TASK-TEST": task(root)}),
                patch("semiconductor_osint.orchestration.completion_summary.load_routing", return_value={}),
                patch("semiconductor_osint.orchestration.completion_summary.route_task", return_value=route),
            ):
                paths = write_completion_summary(root, self._plan(root))
                first = paths[0].read_bytes()
                write_completion_summary(root, self._plan(root))
            self.assertEqual(first, paths[0].read_bytes())
            self.assertTrue(paths[1].is_file())


if __name__ == "__main__":
    unittest.main()
