from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from semiconductor_osint.orchestration.execution import AgentResult
from semiconductor_osint.orchestration.models import TaskRuntimeState, TaskSpec
from semiconductor_osint.orchestration.provider_errors import ProviderErrorCategory
from semiconductor_osint.orchestration.resume import decide_resume
from semiconductor_osint.orchestration.scheduler import ParallelScheduler


def task_spec(path: Path, *, max_attempts: int = 2) -> TaskSpec:
    return TaskSpec(
        task_id="TASK-0204",
        title="resume test",
        priority="P1",
        depends_on=(),
        writable_paths=("allowed.py",),
        forbidden_paths=(),
        exclusive_resources=(),
        task_type="code",
        complexity="high",
        requested_profile="implementer",
        requested_reviewer_profile="reviewer",
        timeout_seconds=60,
        max_attempts=max_attempts,
        test_commands=(),
        contract_path=path / "task.yaml",
    )


class MemoryStore:
    def __init__(self, state: TaskRuntimeState) -> None:
        self.state = state

    def load(self, task_id: str) -> TaskRuntimeState:
        return self.state

    def save(self, state: TaskRuntimeState) -> None:
        self.state = state


def scheduler_for(path: Path, state: TaskRuntimeState, task: TaskSpec) -> ParallelScheduler:
    scheduler = object.__new__(ParallelScheduler)
    scheduler.root = path
    scheduler.plan = SimpleNamespace(plan_id="PLAN-TEST")
    scheduler.tasks = {task.task_id: task}
    scheduler.store = MemoryStore(state)
    scheduler.routing = {}
    scheduler.manager = SimpleNamespace(
        create_task=lambda _task_id, _base: SimpleNamespace(task=path, task_branch="ai/task/test"),
        task_path=lambda _task_id: path,
    )
    return scheduler


def route() -> SimpleNamespace:
    return SimpleNamespace(implementation_profile="implementer", reviewer_profile="reviewer")


def result(path: Path, stage: str, *, returncode: int = 0) -> AgentResult:
    stdout = path / f"{stage}.stdout.log"
    stderr = path / f"{stage}.stderr.log"
    final = path / f"{stage}.final.json"
    stdout.write_text("", encoding="utf-8")
    stderr.write_text("", encoding="utf-8")
    return AgentResult(returncode, stdout, stderr, final, 0.01)


def valid_review() -> dict[str, object]:
    return {
        "task_id": "TASK-0204",
        "verdict": "approved",
        "summary": "ok",
        "blocking_findings": [],
        "non_blocking_findings": [],
        "tests_assessed": [],
        "scope_ok": True,
        "security_ok": True,
        "pit_ok": True,
    }


class ResumeDecisionTests(unittest.TestCase):
    def test_closed_is_skipped_and_approved_integrates(self) -> None:
        self.assertFalse(decide_resume(TaskRuntimeState("T", state="closed"), 2).should_execute)
        approved = decide_resume(TaskRuntimeState("T", state="approved"), 2)
        self.assertTrue(approved.should_execute)
        self.assertEqual(approved.stage, "integration")

    def test_review_failed_resumes_review_only_with_commit(self) -> None:
        decision = decide_resume(
            TaskRuntimeState("T", state="review_failed", attempts=1, implementation_commit="abc"),
            2,
        )
        self.assertEqual(decision.stage, "review")

    def test_all_interrupted_review_states_are_bounded(self) -> None:
        for name in ("review_pending", "reviewing", "review_failed"):
            decision = decide_resume(
                TaskRuntimeState("T", state=name, attempts=2, implementation_commit="abc"),
                2,
            )
            self.assertFalse(decision.should_execute, name)
            self.assertIn("limit reached", decision.reason)

    def test_provider_failure_retry_is_bounded(self) -> None:
        state = TaskRuntimeState(
            "T",
            state="implementation_failed",
            stage="implementation",
            attempts=2,
            last_error_category=ProviderErrorCategory.PROVIDER_SESSION_LIMIT.value,
        )
        self.assertFalse(decide_resume(state, 2).should_execute)

    def test_post_merge_verification_failure_requires_explicit_recovery(self) -> None:
        state = TaskRuntimeState(
            "T",
            state="verification_failed",
            stage="integration",
            attempts=0,
            merge_commit="def456",
        )

        decision = decide_resume(state, 2)

        self.assertFalse(decision.should_execute)
        self.assertIsNone(decision.stage)
        self.assertIn("explicit recovery", decision.reason)
        self.assertEqual(state.merge_commit, "def456")

    def test_integration_verification_failure_without_merge_commit_is_not_resumed(self) -> None:
        state = TaskRuntimeState(
            "T",
            state="verification_failed",
            stage="integration",
            attempts=0,
        )

        decision = decide_resume(state, 2)

        self.assertFalse(decision.should_execute)
        self.assertIsNone(decision.stage)

    def test_verification_failure_with_merge_commit_is_not_resumed(self) -> None:
        state = TaskRuntimeState(
            "T",
            state="verification_failed",
            stage="implementation",
            attempts=0,
            merge_commit="def456",
        )

        decision = decide_resume(state, 2)

        self.assertFalse(decision.should_execute)
        self.assertIsNone(decision.stage)

    def test_pre_commit_verification_failure_resume_is_bounded(self) -> None:
        state = TaskRuntimeState(
            "T",
            state="verification_failed",
            stage="implementation",
            attempts=1,
        )

        decision = decide_resume(state, 2)

        self.assertTrue(decision.should_execute)
        self.assertEqual(decision.stage, "implementation")

        state.attempts = 2
        bounded = decide_resume(state, 2)
        self.assertFalse(bounded.should_execute)
        self.assertIsNone(bounded.stage)
        self.assertIn("limit reached", bounded.reason)

    def test_changes_required_returns_to_implementation_not_review(self) -> None:
        state = TaskRuntimeState(
            "T",
            state="changes_requested",
            stage="review",
            attempts=1,
            implementation_commit="abc",
            last_error_category=ProviderErrorCategory.REVIEW_CHANGES_REQUIRED.value,
        )
        self.assertEqual(decide_resume(state, 2).stage, "implementation")


class SchedulerResumeTests(unittest.TestCase):
    def test_dry_run_does_not_persist_its_base_ref_for_later_execution(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            task = task_spec(path)
            state = TaskRuntimeState(task.task_id)
            scheduler = scheduler_for(path, state, task)
            received_bases: list[str] = []
            scheduler.manager = SimpleNamespace(
                create_task=lambda _task_id, base: (
                    received_bases.append(base)
                    or SimpleNamespace(task=path, task_branch="ai/task/test")
                ),
                task_path=lambda _task_id: path,
            )
            failed = result(path, "implementation", returncode=1)
            failed.stderr_path.write_text("unclassified failure", encoding="utf-8")

            with (
                patch(
                    "semiconductor_osint.orchestration.scheduler.route_task", return_value=route()
                ),
                patch("semiconductor_osint.orchestration.scheduler.run_agent", return_value=failed),
            ):
                scheduler._implement_one(task.task_id, 1, "dry-run-base", True)
                self.assertIsNone(state.base_commit)
                scheduler._implement_one(task.task_id, 1, "execution-base", False)

            self.assertEqual(state.base_commit, "execution-base")
            self.assertEqual(received_bases, ["execution-base"])

    def test_review_resume_leaves_implementation_commit_byte_identical(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            task = task_spec(path)
            commit = "0123456789abcdef"
            state = TaskRuntimeState(
                task.task_id,
                state="review_failed",
                stage="review",
                attempts=0,
                worktree=str(path),
                implementation_commit=commit,
            )
            scheduler = scheduler_for(path, state, task)
            review = result(path, "review")
            review.final_path.write_text(json.dumps(valid_review()), encoding="utf-8")
            with (
                patch(
                    "semiconductor_osint.orchestration.scheduler.route_task", return_value=route()
                ),
                patch("semiconductor_osint.orchestration.scheduler.run_agent", return_value=review),
            ):
                resumed = scheduler._implement_one(task.task_id, 1, "base", False)

            self.assertEqual(resumed.state, "approved")
            self.assertEqual(resumed.implementation_commit, commit)

    def test_scheduler_deduplicates_registered_logs_across_retry(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            task = task_spec(path)
            state = TaskRuntimeState(
                task.task_id, state="implementation_failed", stage="implementation"
            )
            scheduler = scheduler_for(path, state, task)
            failed = result(path, "implementation", returncode=1)
            failed.stderr_path.write_text("unclassified failure", encoding="utf-8")
            with (
                patch(
                    "semiconductor_osint.orchestration.scheduler.route_task", return_value=route()
                ),
                patch("semiconductor_osint.orchestration.scheduler.run_agent", return_value=failed),
            ):
                scheduler._implement_one(task.task_id, 1, "base", False)
                scheduler._implement_one(task.task_id, 1, "base", False)

            self.assertEqual(len(state.logs), 3)
            self.assertEqual(len(state.logs), len(set(state.logs)))
            self.assertEqual(state.attempts, 2)

    def test_invalid_review_output_drives_scheduler_to_review_failed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            task = task_spec(path)
            state = TaskRuntimeState(
                task.task_id,
                state="review_pending",
                stage="review",
                worktree=str(path),
                implementation_commit="abc",
            )
            scheduler = scheduler_for(path, state, task)
            review = result(path, "review")
            review.final_path.write_text('{"verdict":', encoding="utf-8")
            with (
                patch(
                    "semiconductor_osint.orchestration.scheduler.route_task", return_value=route()
                ),
                patch("semiconductor_osint.orchestration.scheduler.run_agent", return_value=review),
            ):
                resumed = scheduler._implement_one(task.task_id, 1, "base", False)

            self.assertEqual(resumed.state, "review_failed")
            self.assertEqual(
                resumed.last_error_category,
                ProviderErrorCategory.INVALID_STRUCTURED_OUTPUT.value,
            )

    def test_review_429_is_provider_failure_not_changes_requested(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            task = task_spec(path)
            state = TaskRuntimeState(
                task.task_id,
                state="review_pending",
                stage="review",
                worktree=str(path),
                implementation_commit="abc",
            )
            scheduler = scheduler_for(path, state, task)
            review = result(path, "review", returncode=1)
            review.stderr_path.write_text(
                "HTTP 429: session usage limit exhausted",
                encoding="utf-8",
            )
            with (
                patch(
                    "semiconductor_osint.orchestration.scheduler.route_task", return_value=route()
                ),
                patch("semiconductor_osint.orchestration.scheduler.run_agent", return_value=review),
            ):
                resumed = scheduler._implement_one(task.task_id, 1, "base", False)

            self.assertEqual(resumed.state, "review_failed")
            self.assertEqual(
                resumed.last_error_category,
                ProviderErrorCategory.PROVIDER_SESSION_LIMIT.value,
            )


if __name__ == "__main__":
    unittest.main()
