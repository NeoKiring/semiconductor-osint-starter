from __future__ import annotations

import json
import importlib.util
import os
import re
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from semiconductor_osint.orchestration.completion_summary import (
    PlanTaskEnumerationError,
    _atomic_path,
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
            self.assertEqual(first["tasks"][0]["test_commands"][0]["last_known_outcome"], "unknown")

    def test_current_attempt_test_result_overrides_cumulative_failure_history(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            state_path = root / ".orchestrator/state/PLAN-TEST/TASK-TEST.json"
            state_path.parent.mkdir(parents=True)
            state_path.write_text(json.dumps({
                "task_id": "TASK-TEST", "state": "closed", "attempts": 2,
                "implementation_commit": "current", "errors": ["Task tests failed: python -m unittest"],
            }), encoding="utf-8")
            logs = root / ".orchestrator/logs/PLAN-TEST/TASK-TEST"
            for number, commit, returncode in ((1, "old", 1), (2, "current", 0)):
                attempt = logs / f"attempt-{number:03d}"
                attempt.mkdir(parents=True)
                (attempt / "implementation.final.json").write_text(json.dumps({
                    "implementation_commit": commit,
                    "test_outcomes": [{"command": "python -m unittest", "returncode": returncode}],
                }), encoding="utf-8")
            task_summary = self._summary(root)["tasks"][0]
            self.assertEqual(task_summary["test_commands"][0]["last_known_outcome"], "passed")
            self.assertEqual(
                [entry["test_commands"][0]["last_known_outcome"] for entry in task_summary["test_history"]],
                ["failed", "passed"],
            )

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
                first = Path(_atomic_path(paths[0])).read_bytes()
                write_completion_summary(root, self._plan(root))
            self.assertEqual(first, Path(_atomic_path(paths[0])).read_bytes())
            self.assertTrue(Path(_atomic_path(paths[1])).is_file())

    def _cli_module(self):
        script = Path(__file__).resolve().parents[2] / "scripts" / "parallel_orchestrator.py"
        spec = importlib.util.spec_from_file_location("parallel_orchestrator_test", script)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_cli_summary_writes_complete_atomic_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / "日本語のworktree"
            route = SimpleNamespace(implementation_profile="impl", reviewer_profile="review", implementation_model="i", reviewer_model="r")
            module = self._cli_module()
            module.ROOT = root
            fake_scheduler = SimpleNamespace(write_completion_summary=lambda: write_completion_summary(root, self._plan(root)))
            with (
                patch.object(module, "scheduler", return_value=fake_scheduler),
                patch("semiconductor_osint.orchestration.completion_summary.load_tasks", return_value={"TASK-TEST": task(root)}),
                patch("semiconductor_osint.orchestration.completion_summary.load_routing", return_value={}),
                patch("semiconductor_osint.orchestration.completion_summary.route_task", return_value=route),
                patch("semiconductor_osint.orchestration.completion_summary.os.replace", wraps=os.replace) as replace,
                patch("semiconductor_osint.orchestration.completion_summary.os.fsync", wraps=os.fsync) as fsync,
            ):
                self.assertEqual(module.main(["summary", "--plan", "plan.json"]), 0)
            directory = root / ".orchestrator/summaries/PLAN-TEST"
            self.assertEqual(json.loads(Path(_atomic_path(directory / "completion-summary.json")).read_text(encoding="utf-8"))["plan_id"], "PLAN-TEST")
            self.assertIn("# Completion summary", Path(_atomic_path(directory / "completion-summary.md")).read_text(encoding="utf-8"))
            self.assertFalse(any(name.endswith(".tmp") for name in os.listdir(_atomic_path(directory))))
            self.assertGreaterEqual(replace.call_count, 2)
            self.assertGreaterEqual(fsync.call_count, 2)
            shutil.rmtree(_atomic_path(Path(temporary).resolve()))

    def test_cli_summary_replace_failure_preserves_existing_json_and_returns_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            directory = root / ".orchestrator/summaries/PLAN-TEST"
            directory.mkdir(parents=True)
            target = directory / "completion-summary.json"
            Path(_atomic_path(target)).write_text('{"known":"good"}\n', encoding="utf-8")
            module = self._cli_module()
            module.ROOT = root
            fake_scheduler = SimpleNamespace(write_completion_summary=lambda: write_completion_summary(root, self._plan(root)))
            route = SimpleNamespace(implementation_profile="impl", reviewer_profile="review", implementation_model="i", reviewer_model="r")
            with (
                patch.object(module, "scheduler", return_value=fake_scheduler),
                patch("semiconductor_osint.orchestration.completion_summary.load_tasks", return_value={"TASK-TEST": task(root)}),
                patch("semiconductor_osint.orchestration.completion_summary.load_routing", return_value={}),
                patch("semiconductor_osint.orchestration.completion_summary.route_task", return_value=route),
                patch("semiconductor_osint.orchestration.results.os.replace", side_effect=OSError("injected replace failure")),
            ):
                self.assertEqual(module.main(["summary", "--plan", "plan.json"]), 1)
            self.assertEqual(Path(_atomic_path(target)).read_text(encoding="utf-8"), '{"known":"good"}\n')
            self.assertEqual(list(directory.glob("*.tmp")), [])

    def test_markdown_replace_failure_happens_after_complete_json_and_recovers(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            directory = root / ".orchestrator/summaries/PLAN-TEST"
            directory.mkdir(parents=True)
            markdown = directory / "completion-summary.md"
            Path(_atomic_path(markdown)).write_text("known good\n", encoding="utf-8")
            route = SimpleNamespace(implementation_profile="impl", reviewer_profile="review", implementation_model="i", reviewer_model="r")
            patches = (
                patch("semiconductor_osint.orchestration.completion_summary.load_tasks", return_value={"TASK-TEST": task(root)}),
                patch("semiconductor_osint.orchestration.completion_summary.load_routing", return_value={}),
                patch("semiconductor_osint.orchestration.completion_summary.route_task", return_value=route),
            )
            with patches[0], patches[1], patches[2], patch(
                "semiconductor_osint.orchestration.completion_summary._replace_text_atomic",
                side_effect=OSError("injected Markdown replace failure"),
            ) as replace:
                with self.assertRaises(OSError):
                    write_completion_summary(root, self._plan(root))

            json_path = directory / "completion-summary.json"
            self.assertEqual(json.loads(Path(_atomic_path(json_path)).read_text(encoding="utf-8"))["plan_id"], "PLAN-TEST")
            self.assertEqual(Path(_atomic_path(markdown)).read_text(encoding="utf-8"), "known good\n")
            self.assertEqual(replace.call_count, 1)
            temporary_path = Path(replace.call_args.args[0])
            self.assertEqual(str(temporary_path.parent), _atomic_path(directory))
            self.assertIn(".completion-summary.md.", temporary_path.name)
            self.assertFalse(temporary_path.exists())

            with patches[0], patches[1], patches[2]:
                write_completion_summary(root, self._plan(root))
            self.assertIn("# Completion summary", Path(_atomic_path(markdown)).read_text(encoding="utf-8"))

    def test_long_japanese_summary_path_is_complete_for_both_formats(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / ("日本語" * 35) / ("nested" * 25)
            route = SimpleNamespace(implementation_profile="impl", reviewer_profile="review", implementation_model="i", reviewer_model="r")
            with (
                patch("semiconductor_osint.orchestration.completion_summary.load_tasks", return_value={"TASK-TEST": task(root)}),
                patch("semiconductor_osint.orchestration.completion_summary.load_routing", return_value={}),
                patch("semiconductor_osint.orchestration.completion_summary.route_task", return_value=route),
            ):
                json_path, markdown_path = write_completion_summary(root, self._plan(root))
            self.assertGreater(len(str(json_path.resolve())), 260)
            self.assertIsInstance(json.loads(Path(_atomic_path(json_path)).read_text(encoding="utf-8")), dict)
            self.assertTrue(Path(_atomic_path(markdown_path)).read_text(encoding="utf-8").endswith("\n"))
            shutil.rmtree(_atomic_path(Path(temporary).resolve()))

    def test_state_only_task_fails_closed_and_cli_is_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            state = root / ".orchestrator/state/PLAN-TEST/TASK-UNAUTHORIZED.json"
            state.parent.mkdir(parents=True)
            state.write_text('{"task_id":"TASK-UNAUTHORIZED","state":"closed"}', encoding="utf-8")
            with self.assertRaisesRegex(PlanTaskEnumerationError, "TASK-UNAUTHORIZED"):
                self._summary(root)
            module = self._cli_module()
            module.ROOT = root
            fake = SimpleNamespace(write_completion_summary=lambda: write_completion_summary(root, self._plan(root)))
            with patch.object(module, "scheduler", return_value=fake):
                self.assertEqual(module.main(["summary", "--plan", "plan.json"]), 1)

    def test_amendment_authorizes_state_only_task(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan = self._plan(root)
            plan.path.write_text(json.dumps({"amendments": [{"omitted_task_id": "TASK-ADDED"}]}), encoding="utf-8")
            state = root / ".orchestrator/state/PLAN-TEST/TASK-ADDED.json"
            state.parent.mkdir(parents=True)
            state.write_text('{"task_id":"TASK-ADDED","state":"closed"}', encoding="utf-8")
            added = replace(task(root), task_id="TASK-ADDED", contract_path=root / "TASK-ADDED.yaml")
            route = SimpleNamespace(implementation_profile="impl", reviewer_profile="review", implementation_model="i", reviewer_model="r")
            with (
                patch("semiconductor_osint.orchestration.completion_summary.load_tasks", return_value={"TASK-TEST": task(root), "TASK-ADDED": added}),
                patch("semiconductor_osint.orchestration.completion_summary.load_routing", return_value={}),
                patch("semiconductor_osint.orchestration.completion_summary.route_task", return_value=route),
            ):
                summary = build_completion_summary(root, plan)
            self.assertEqual([item["task_id"] for item in summary["tasks"]], ["TASK-TEST", "TASK-ADDED"])

    def test_latest_review_separates_current_and_historical_findings(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            state = root / ".orchestrator/state/PLAN-TEST/TASK-TEST.json"
            state.parent.mkdir(parents=True)
            state.write_text(json.dumps({"task_id": "TASK-TEST", "state": "closed", "attempts": 2, "implementation_commit": "current", "verdict": "approved"}), encoding="utf-8")
            logs = root / ".orchestrator/logs/PLAN-TEST/TASK-TEST"
            logs.mkdir(parents=True)
            (logs / "review.final.json").write_text(json.dumps({"verdict": "changes_required", "blocking_findings": ["old"]}), encoding="utf-8")
            current = logs / "attempt-002"
            current.mkdir()
            (current / "implementation.final.json").write_text('{"implementation_commit":"current"}', encoding="utf-8")
            (current / "review.final.json").write_text('{"verdict":"approved","blocking_findings":[]}', encoding="utf-8")
            summary = self._summary(root)["tasks"][0]
            self.assertEqual(summary["current_unresolved"], [])
            self.assertEqual(summary["historical_blocking_findings"], [{"attempt": 1, "finding": "old"}])

    def test_followup_resolution_and_markdown_schema(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan = PlanSpec("PLAN-TEST", "test", "HEAD", "integration", 1, ("TASK-SOURCE", "TASK-FOLLOWUP"), ("TASK-SOURCE", "TASK-FOLLOWUP"), root / "plan.json")
            directory = root / ".orchestrator/state/PLAN-TEST"
            directory.mkdir(parents=True)
            (directory / "TASK-SOURCE.json").write_text(json.dumps({"task_id": "TASK-SOURCE", "state": "closed", "closure_reason": "resolved_by_followup", "resolved_by": "TASK-FOLLOWUP"}), encoding="utf-8")
            (directory / "TASK-FOLLOWUP.json").write_text(json.dumps({"task_id": "TASK-FOLLOWUP", "state": "closed", "verdict": "approved", "merge_commit": "a" * 40, "resolves_tasks": ["TASK-SOURCE"]}), encoding="utf-8")
            base = task(root)
            tasks = {task_id: replace(base, task_id=task_id, contract_path=root / f"{task_id}.yaml") for task_id in plan.task_ids}
            route = SimpleNamespace(implementation_profile="impl", reviewer_profile="review", implementation_model="i", reviewer_model="r")
            with (
                patch("semiconductor_osint.orchestration.completion_summary.load_tasks", return_value=tasks),
                patch("semiconductor_osint.orchestration.completion_summary.load_routing", return_value={}),
                patch("semiconductor_osint.orchestration.completion_summary.route_task", return_value=route),
                patch("semiconductor_osint.orchestration.completion_summary._merge_commit_reachable", return_value=True),
            ):
                json_path, markdown_path = write_completion_summary(root, plan)
            summary = json.loads(Path(_atomic_path(json_path)).read_text(encoding="utf-8"))
            markdown = Path(_atomic_path(markdown_path)).read_text(encoding="utf-8")
            self.assertEqual(summary["tasks"][0]["resolution_status"], "resolved_by_followup")
            self.assertEqual(summary["tasks"][0]["current_unresolved"], [])
            self.assertEqual({item["task_id"] for item in summary["tasks"]}, set(re.findall(r"^### (TASK-[^ ]+)", markdown, re.MULTILINE)))
            for label in ("Resolves tasks", "Resolved by", "Closure reason", "Current test outcome"):
                self.assertIn(f"- {label}:", markdown)


if __name__ == "__main__":
    unittest.main()
