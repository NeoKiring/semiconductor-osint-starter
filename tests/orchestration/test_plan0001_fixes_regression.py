from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from semiconductor_osint.orchestration.execution import _prompt, run_test_commands, worktree_environment
from semiconductor_osint.orchestration.models import TaskRuntimeState, TaskSpec
from semiconductor_osint.orchestration.scheduler import ParallelScheduler, _review_verdict
from semiconductor_osint.orchestration.worktrees import git


def task_spec(contract_path: Path, *, test_commands: tuple[str, ...] = ()) -> TaskSpec:
    return TaskSpec(
        task_id="TASK-0201",
        title="Regression test task",
        priority="P0",
        depends_on=(),
        writable_paths=("tests/orchestration/test_plan0001_fixes_regression.py",),
        forbidden_paths=(),
        exclusive_resources=(),
        task_type="code",
        complexity="medium",
        requested_profile="test",
        requested_reviewer_profile="test",
        timeout_seconds=60,
        max_attempts=1,
        test_commands=test_commands,
        contract_path=contract_path,
    )


def review_result() -> dict[str, object]:
    return {
        "task_id": "TASK-0201",
        "verdict": "approved",
        "summary": "reviewed",
        "blocking_findings": [],
        "non_blocking_findings": [],
        "tests_assessed": [],
        "scope_ok": True,
        "security_ok": True,
        "pit_ok": True,
    }


class Plan0001FixesRegressionTests(unittest.TestCase):
    def test_worktree_environment_prepends_its_own_source(self) -> None:
        worktree = Path("C:/tmp/日本語/worktree")
        with patch.dict(os.environ, {"PYTHONPATH": "existing-path"}, clear=False):
            environment = worktree_environment(worktree)

        self.assertEqual(environment["PYTHONPATH"], f"{worktree / 'src'}{os.pathsep}existing-path")

    def test_test_commands_receive_worktree_pythonpath(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            worktree = Path(temporary) / "日本語"
            worktree.mkdir()
            task = task_spec(worktree / "task.yaml", test_commands=("python -c \"pass\"",))
            with patch("semiconductor_osint.orchestration.execution.subprocess.run") as run:
                run.return_value = SimpleNamespace(returncode=0)
                run_test_commands(task, worktree)

        self.assertEqual(run.call_args.kwargs["env"]["PYTHONPATH"].split(os.pathsep)[0], str(worktree / "src"))

    def test_cp932_bytes_are_replaced_while_reading_review_result(self) -> None:
        result = review_result()
        result["summary"] = "before PLACEHOLDER after"
        with tempfile.TemporaryDirectory() as temporary:
            final_path = Path(temporary) / "review.final.json"
            final_path.write_bytes(json.dumps(result).replace("PLACEHOLDER", "\x82\xa0").encode("latin-1"))
            self.assertEqual(_review_verdict(final_path, "TASK-0201"), "approved")

    def test_invalid_or_incomplete_review_json_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            final_path = Path(temporary) / "review.final.json"
            final_path.write_text('{"task_id": "TASK-0201", "verdict": "approved"}', encoding="utf-8")
            with self.assertRaises(ValueError):
                _review_verdict(final_path, "TASK-0201")

    def test_closed_task_is_returned_without_worktree_or_agent_work(self) -> None:
        task = task_spec(Path("task.yaml"))
        closed = TaskRuntimeState(task_id=task.task_id, state="closed", attempts=3)
        scheduler = object.__new__(ParallelScheduler)
        scheduler.tasks = {task.task_id: task}
        scheduler.store = SimpleNamespace(load=lambda task_id: closed)
        scheduler.manager = SimpleNamespace(create_task=lambda *args: self.fail("closed task created a worktree"))
        with patch("semiconductor_osint.orchestration.scheduler.route_task", side_effect=AssertionError("closed task routed")):
            self.assertIs(scheduler._implement_one(task.task_id, 1, "base", False), closed)

    def test_contract_is_inlined_in_both_prompts_and_review_uses_tools(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            contract = Path(temporary) / "TASK-0201.yaml"
            contract.write_text("task_id: TASK-0201\nacceptance_criteria:\n  - preserve this text\n", encoding="utf-8")
            task = task_spec(contract)
            implementation = _prompt(task, "implementation", "base")
            review = _prompt(task, "review", "base")

        self.assertIn("preserve this text", implementation)
        self.assertIn("preserve this text", review)
        self.assertIn("Read, Glob, and Grep", review)

    def test_git_helper_decodes_invalid_bytes_with_replacement(self) -> None:
        with patch("semiconductor_osint.orchestration.worktrees.subprocess.run") as run:
            run.return_value = SimpleNamespace(returncode=0, stdout="", stderr="")
            git(Path("."), "status")

        self.assertEqual(run.call_args.kwargs["encoding"], "utf-8")
        self.assertEqual(run.call_args.kwargs["errors"], "replace")


if __name__ == "__main__":
    unittest.main()
