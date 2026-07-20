from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from semiconductor_osint.orchestration.completion_summary import build_completion_summary
from semiconductor_osint.orchestration.models import PlanSpec, TaskSpec

COMMAND = "python -m unittest"


class AttemptScopedOutcomeTests(unittest.TestCase):
    def _task(self, root: Path) -> TaskSpec:
        return TaskSpec(
            task_id="TASK-TEST",
            title="summary",
            priority="P1",
            depends_on=(),
            writable_paths=(),
            forbidden_paths=(),
            exclusive_resources=(),
            task_type="code",
            complexity="medium",
            requested_profile="impl",
            requested_reviewer_profile="review",
            timeout_seconds=30,
            max_attempts=4,
            test_commands=(COMMAND,),
            contract_path=root / "TASK-TEST.yaml",
        )

    def _write_state(self, root: Path, commit: str = "current") -> None:
        path = root / ".orchestrator/state/PLAN-TEST/TASK-TEST.json"
        path.parent.mkdir(parents=True)
        path.write_text(
            json.dumps(
                {
                    "task_id": "TASK-TEST",
                    "state": "closed",
                    "attempts": 2,
                    "implementation_commit": commit,
                }
            ),
            encoding="utf-8",
        )

    def _attempt(
        self,
        root: Path,
        number: int,
        *,
        commit: str | None = None,
        returncode: int | None = None,
        final: object | None = None,
        stderr: str | None = None,
    ) -> Path:
        directory = root / f".orchestrator/logs/PLAN-TEST/TASK-TEST/attempt-{number:03d}"
        directory.mkdir(parents=True)
        if final is None and (commit is not None or returncode is not None):
            final = {}
            if commit is not None:
                final["implementation_commit"] = commit
            if returncode is not None:
                final["test_outcomes"] = [{"command": COMMAND, "returncode": returncode}]
        if final is not None:
            (directory / "implementation.final.json").write_text(
                json.dumps(final), encoding="utf-8"
            )
        if stderr is not None:
            (directory / "implementation.stderr.log").write_text(stderr, encoding="utf-8")
        return directory

    def _summary(self, root: Path) -> dict:
        plan = PlanSpec(
            "PLAN-TEST",
            "test",
            "HEAD",
            "test",
            1,
            ("TASK-TEST",),
            ("TASK-TEST",),
            root / "plan.json",
        )
        route = SimpleNamespace(
            implementation_profile="impl",
            reviewer_profile="review",
            implementation_model="i",
            reviewer_model="r",
        )
        with (
            patch(
                "semiconductor_osint.orchestration.completion_summary.load_tasks",
                return_value={"TASK-TEST": self._task(root)},
            ),
            patch(
                "semiconductor_osint.orchestration.completion_summary.load_routing", return_value={}
            ),
            patch(
                "semiconductor_osint.orchestration.completion_summary.route_task",
                return_value=route,
            ),
        ):
            return build_completion_summary(root, plan)["tasks"][0]

    def test_current_pass_preserves_prior_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._write_state(root)
            self._attempt(root, 1, commit="old", returncode=1)
            self._attempt(root, 2, commit="current", returncode=0)
            summary = self._summary(root)
            self.assertEqual(summary["test_commands"][0]["last_known_outcome"], "passed")
            self.assertEqual(
                [
                    item["test_commands"][0]["last_known_outcome"]
                    for item in summary["test_history"]
                ],
                ["failed", "passed"],
            )

    def test_current_failure_is_not_hidden_by_prior_pass(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._write_state(root)
            self._attempt(root, 1, commit="old", returncode=0)
            self._attempt(root, 2, commit="current", returncode=1)
            self.assertEqual(
                self._summary(root)["test_commands"][0]["last_known_outcome"], "failed"
            )

    def test_newest_complete_result_within_current_attempt_is_selected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._write_state(root)
            self._attempt(
                root,
                1,
                final={
                    "implementation_commit": "current",
                    "deterministic_test_results": [
                        {"test_outcomes": {COMMAND: "failed"}},
                        {"test_outcomes": {COMMAND: "passed"}},
                    ],
                },
            )
            self.assertEqual(
                self._summary(root)["test_commands"][0]["last_known_outcome"], "passed"
            )

    def test_past_provider_failure_is_history_not_current(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._write_state(root)
            self._attempt(root, 1, stderr="429 rate limit exceeded")
            self._attempt(root, 2, commit="current", returncode=0)
            summary = self._summary(root)
            self.assertEqual(summary["test_commands"][0]["last_known_outcome"], "passed")
            self.assertEqual(
                summary["test_history"][0]["provider_failure_category"], "provider_rate_limit"
            )

    def test_missing_or_ambiguous_mapping_fails_closed(self) -> None:
        for commits in (("old",), ("current", "current")):
            with self.subTest(commits=commits), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                self._write_state(root)
                for number, commit in enumerate(commits, 1):
                    self._attempt(root, number, commit=commit, returncode=0)
                self.assertEqual(
                    self._summary(root)["test_commands"][0]["last_known_outcome"], "unknown"
                )

    def test_contradictory_identifiers_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._write_state(root)
            self._attempt(
                root,
                1,
                final={
                    "implementation_commit": "current",
                    "artifact_identifier": "different",
                    "test_outcomes": {COMMAND: "passed"},
                },
            )
            self.assertEqual(
                self._summary(root)["test_commands"][0]["last_known_outcome"], "unknown"
            )

    def test_incomplete_result_is_history_but_never_adopted(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._write_state(root)
            directory = self._attempt(root, 1)
            (directory / "implementation.final.json").write_text(
                '{"implementation_commit":"current"', encoding="utf-8"
            )
            summary = self._summary(root)
            self.assertEqual(summary["test_commands"][0]["last_known_outcome"], "unknown")
            self.assertEqual(summary["test_history"][0]["implementation_result"], "incomplete")

    def test_real_legacy_invocation_shape_is_unknown_with_full_history(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._write_state(root)
            self._attempt(root, 1, final="implementation completed; tests passed")
            review = self._attempt(root, 2)
            (review / "review.final.json").write_text(
                json.dumps({"verdict": "changes_required"}), encoding="utf-8"
            )
            self._attempt(root, 3, final="remediation completed; tests passed")
            review = self._attempt(root, 4)
            (review / "review.final.json").write_text(
                json.dumps({"verdict": "approved"}), encoding="utf-8"
            )
            first = self._summary(root)
            second = self._summary(root)
            self.assertEqual(first, second)
            self.assertEqual(first["test_commands"][0]["last_known_outcome"], "unknown")
            self.assertEqual([item["attempt"] for item in first["test_history"]], [1, 2, 3, 4])


if __name__ == "__main__":
    unittest.main()
