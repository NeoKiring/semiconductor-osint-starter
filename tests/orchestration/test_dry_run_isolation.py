from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from semiconductor_osint.orchestration.execution import AgentResult
from semiconductor_osint.orchestration.models import TaskRuntimeState, TaskSpec
from semiconductor_osint.orchestration.scheduler import ParallelScheduler
from semiconductor_osint.orchestration.worktrees import git


class MemoryStore:
    def __init__(self, state: TaskRuntimeState) -> None:
        self.state = state
        self.saves = 0

    def load(self, _task_id: str) -> TaskRuntimeState:
        return self.state

    def save(self, state: TaskRuntimeState) -> None:
        self.state = state
        self.saves += 1


class RecordingManager:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.created_from: list[str] = []

    def create_task(self, _task_id: str, base: str) -> SimpleNamespace:
        self.created_from.append(base)
        return SimpleNamespace(task=self.path, task_branch="ai/task/test")

    def task_path(self, _task_id: str) -> Path:
        return self.path


def task_spec(path: Path) -> TaskSpec:
    return TaskSpec(
        task_id="TASK-0210",
        title="dry-run isolation",
        priority="P0",
        depends_on=(),
        writable_paths=("allowed.py",),
        forbidden_paths=(),
        exclusive_resources=(),
        task_type="code",
        complexity="high",
        requested_profile="implementer",
        requested_reviewer_profile="reviewer",
        timeout_seconds=60,
        max_attempts=2,
        test_commands=(),
        contract_path=path / "task.yaml",
    )


def scheduler_for(
    path: Path, state: TaskRuntimeState
) -> tuple[ParallelScheduler, RecordingManager]:
    scheduler = object.__new__(ParallelScheduler)
    scheduler.root = path
    scheduler.plan = SimpleNamespace(plan_id="PLAN-TEST", base_ref="main")
    scheduler.tasks = {state.task_id: task_spec(path)}
    scheduler.store = MemoryStore(state)
    scheduler.routing = {}
    manager = RecordingManager(path)
    scheduler.manager = manager
    return scheduler, manager


def route() -> SimpleNamespace:
    return SimpleNamespace(implementation_profile="implementer", reviewer_profile="reviewer")


def failed_agent_result(path: Path) -> AgentResult:
    stdout = path / "implementation.stdout.log"
    stderr = path / "implementation.stderr.log"
    final = path / "implementation.final.json"
    stdout.write_text("", encoding="utf-8")
    stderr.write_text("test failure", encoding="utf-8")
    return AgentResult(1, stdout, stderr, final, 0.01)


def initialize_repository(path: Path) -> tuple[str, str]:
    path.mkdir(parents=True)
    git(path, "init")
    git(path, "config", "user.name", "Dry Run Test")
    git(path, "config", "user.email", "dry-run@example.invalid")
    marker = path / "marker.txt"
    marker.write_text("first\n", encoding="utf-8")
    git(path, "add", "marker.txt")
    git(path, "commit", "-m", "first")
    first = git(path, "rev-parse", "HEAD").stdout.strip()
    marker.write_text("second\n", encoding="utf-8")
    git(path, "commit", "-am", "second")
    second = git(path, "rev-parse", "HEAD").stdout.strip()
    return first, second


class DryRunIsolationTests(unittest.TestCase):
    def test_repeated_dry_runs_do_not_pollute_later_execution(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "repo"
            _, integration_head = initialize_repository(path)
            state = TaskRuntimeState("TASK-0210")
            scheduler, manager = scheduler_for(path, state)

            with (
                patch(
                    "semiconductor_osint.orchestration.scheduler.route_task", return_value=route()
                ),
                patch("semiconductor_osint.orchestration.scheduler.run_agent") as run_agent,
            ):
                for _ in range(3):
                    scheduler._implement_one(state.task_id, 1, "main", True)
                run_agent.assert_not_called()
                self.assertIsNone(state.base_commit)
                self.assertEqual(state.attempts, 0)
                self.assertEqual(manager.created_from, [])

                run_agent.return_value = failed_agent_result(path)
                scheduler._implement_one(state.task_id, 1, integration_head, False)

            self.assertEqual(state.base_commit, integration_head)
            self.assertEqual(manager.created_from, [integration_head])

    def test_authorized_resolvable_fixed_base_survives_dry_and_real_runs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "repo"
            authorized_base, integration_head = initialize_repository(path)
            state = TaskRuntimeState("TASK-0210", base_commit=authorized_base)
            scheduler, manager = scheduler_for(path, state)

            with (
                patch(
                    "semiconductor_osint.orchestration.scheduler.route_task", return_value=route()
                ),
                patch(
                    "semiconductor_osint.orchestration.scheduler.run_agent",
                    return_value=failed_agent_result(path),
                ),
            ):
                scheduler._implement_one(state.task_id, 1, "main", True)
                self.assertEqual(state.base_commit, authorized_base)
                scheduler._implement_one(state.task_id, 1, integration_head, False)

            self.assertEqual(state.base_commit, authorized_base)
            self.assertEqual(manager.created_from, [authorized_base])
            self.assertFalse(any("Rejected persisted base_commit" in item for item in state.errors))

    def test_legacy_symbolic_base_is_substituted_and_audited(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "repo"
            _, integration_head = initialize_repository(path)
            state = TaskRuntimeState("TASK-0210", base_commit="main")
            scheduler, manager = scheduler_for(path, state)

            with (
                patch(
                    "semiconductor_osint.orchestration.scheduler.route_task", return_value=route()
                ),
                patch(
                    "semiconductor_osint.orchestration.scheduler.run_agent",
                    return_value=failed_agent_result(path),
                ),
            ):
                scheduler._implement_one(state.task_id, 1, integration_head, False)

            self.assertEqual(state.base_commit, integration_head)
            self.assertEqual(manager.created_from, [integration_head])
            self.assertEqual(state.attempts, 1)
            audit = state.errors[0]
            self.assertIn("'main'", audit)
            self.assertIn(integration_head, audit)
            self.assertIn("symbolic base_ref", audit)

    def test_malformed_and_unresolvable_bases_fail_closed(self) -> None:
        stale_values = ("abc123", "g" * 40, "0" * 40)
        for stale_base in stale_values:
            with self.subTest(stale_base=stale_base), tempfile.TemporaryDirectory() as temporary:
                path = Path(temporary) / "repo"
                _, integration_head = initialize_repository(path)
                state = TaskRuntimeState("TASK-0210", base_commit=stale_base)
                scheduler, manager = scheduler_for(path, state)

                with (
                    patch(
                        "semiconductor_osint.orchestration.scheduler.route_task",
                        return_value=route(),
                    ),
                    patch(
                        "semiconductor_osint.orchestration.scheduler.run_agent",
                        return_value=failed_agent_result(path),
                    ),
                ):
                    scheduler._implement_one(state.task_id, 1, integration_head, False)

                self.assertEqual(state.base_commit, integration_head)
                self.assertEqual(manager.created_from, [integration_head])
                self.assertIn(repr(stale_base), state.errors[0])

    def test_dry_run_creates_no_execution_artifacts_or_attempt(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "repo"
            initialize_repository(path)
            state = TaskRuntimeState("TASK-0210")
            scheduler, manager = scheduler_for(path, state)

            with (
                patch(
                    "semiconductor_osint.orchestration.scheduler.route_task", return_value=route()
                ),
                patch("semiconductor_osint.orchestration.scheduler.run_agent") as run_agent,
            ):
                scheduler._implement_one(state.task_id, 1, "main", True)

            run_agent.assert_not_called()
            self.assertEqual(manager.created_from, [])
            self.assertEqual(state.attempts, 0)
            self.assertIsNone(state.worktree)
            self.assertIsNone(state.branch)
            self.assertIsNone(state.implementation_commit)

    def test_closed_task_is_never_reexecuted_by_scheduler(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "repo"
            initialize_repository(path)
            state = TaskRuntimeState("TASK-0210", state="closed", attempts=2)
            scheduler, manager = scheduler_for(path, state)

            with patch(
                "semiconductor_osint.orchestration.scheduler.route_task",
                side_effect=AssertionError("closed task was routed"),
            ):
                returned = scheduler._implement_one(state.task_id, 1, "main", False)

            self.assertIs(returned, state)
            self.assertEqual(manager.created_from, [])
            self.assertEqual(state.attempts, 2)

    def test_resolvable_base_validation_handles_japanese_windows_path(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            worktree = Path(temporary)
            repository = Path("C:/日本語投資インテリジェンス/repo")
            authorized_base = "a" * 40
            integration_head = "b" * 40
            state = TaskRuntimeState("TASK-0210", base_commit=authorized_base)
            scheduler, manager = scheduler_for(worktree, state)
            scheduler.root = repository

            with (
                patch(
                    "semiconductor_osint.orchestration.scheduler.route_task", return_value=route()
                ),
                patch(
                    "semiconductor_osint.orchestration.scheduler.git",
                    return_value=SimpleNamespace(returncode=0),
                ) as resolve_commit,
                patch(
                    "semiconductor_osint.orchestration.scheduler.run_agent",
                    return_value=failed_agent_result(worktree),
                ),
            ):
                scheduler._implement_one(state.task_id, 1, integration_head, False)

            self.assertEqual(state.base_commit, authorized_base)
            self.assertEqual(manager.created_from, [authorized_base])
            self.assertEqual(resolve_commit.call_args.args[0], repository)


if __name__ == "__main__":
    unittest.main()
