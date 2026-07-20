from __future__ import annotations

import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .attempt_logs import deduplicate_log_paths
from .completion_summary import write_completion_summary
from .execution import run_agent, run_test_commands, worktree_environment
from .models import PlanSpec, Route, TaskRuntimeState, TaskSpec
from .planner import build_waves, load_tasks, validate_plan
from .provider_errors import ProviderErrorCategory, classify_agent_failure
from .process_registry import (
    ProcessDescriptor,
    StdlibProcessInfoProvider,
    detect_stale,
    fingerprint_command,
    local_host,
    update_heartbeat,
)
from .resume import decide_resume
from .routing import load_routing, route_task
from .state import StateStore
from .worktrees import WorktreeManager, git


class OrchestrationError(RuntimeError):
    pass


_REVIEW_REQUIRED_FIELDS = {
    "task_id": str,
    "verdict": str,
    "summary": str,
    "blocking_findings": list,
    "non_blocking_findings": list,
    "tests_assessed": list,
    "scope_ok": bool,
    "security_ok": bool,
    "pit_ok": bool,
}
_REVIEW_VERDICTS = {
    "approved",
    "approved_with_non_blocking_findings",
    "changes_required",
    "rejected",
}
_FULL_COMMIT_HASH = re.compile(r"[0-9a-fA-F]{40}").fullmatch


def _review_verdict(final_path: Path, task_id: str) -> str:
    """Validate the complete review-result contract before acting on its verdict."""
    result = json.loads(final_path.read_text(encoding="utf-8", errors="replace"))
    if not isinstance(result, dict) or set(result) != set(_REVIEW_REQUIRED_FIELDS):
        raise ValueError("review result does not match the required object fields")
    if result["task_id"] != task_id:
        raise ValueError("review result task_id does not match the task under review")
    if result["verdict"] not in _REVIEW_VERDICTS:
        raise ValueError("review result has an unsupported verdict")
    for field, expected_type in _REVIEW_REQUIRED_FIELDS.items():
        if type(result[field]) is not expected_type:
            raise ValueError(f"review result field {field!r} has the wrong type")
    for field in ("blocking_findings", "non_blocking_findings", "tests_assessed"):
        if not all(isinstance(item, str) for item in result[field]):
            raise ValueError(f"review result field {field!r} must contain only strings")
    return result["verdict"]


def _captured_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _result_present(path: Path) -> bool:
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


class ParallelScheduler:
    def __init__(self, root: Path, plan: PlanSpec) -> None:
        self.root = root
        self.plan = plan
        self.tasks = load_tasks(root, plan)
        self.routing = load_routing(root)
        self.policy = json.loads((root / "orchestration/policy.json").read_text(encoding="utf-8"))
        self.store = StateStore(root, plan.plan_id)
        self.manager = WorktreeManager(
            root, plan.plan_id, plan.integration_branch, self.policy["worktree_parent_name"]
        )
        self.waves = build_waves(root, plan, self.tasks)

    @staticmethod
    def _register_process(state: TaskRuntimeState, stage: str) -> None:
        """Record this local scheduler as the agent-stage owner; never control it."""
        now = datetime.now(UTC).isoformat()
        process_start = StdlibProcessInfoProvider().start_time(os.getpid()) or now
        descriptor = ProcessDescriptor(
            pid=os.getpid(),
            process_start_time=process_start,
            host=local_host(),
            stage=stage,
            command_fingerprint=fingerprint_command(f"agent:{state.task_id}:{stage}"),
            heartbeat_at=now,
            agent_kind="cli_agent",
        )
        state.process = descriptor.to_dict()

    def _heartbeat_and_clear_process(self, state: TaskRuntimeState) -> None:
        if state.process:
            try:
                descriptor = ProcessDescriptor.from_dict(state.process)
                # Persist a final heartbeat before finalizing the completed stage.
                state.process = update_heartbeat(descriptor, datetime.now(UTC)).to_dict()
                self.store.save(state)
            except (KeyError, TypeError, ValueError):
                pass
        state.process = None

    def validate(self) -> list[str]:
        return [
            f"{i.severity}: {i.message}" for i in validate_plan(self.root, self.plan, self.tasks)
        ]

    def describe(self) -> list[dict]:
        output = []
        for index, wave in enumerate(self.waves, start=1):
            tasks = []
            for task_id in wave:
                task = self.tasks[task_id]
                route = route_task(task, self.routing)
                tasks.append(
                    {
                        "task_id": task_id,
                        "implementation": route.implementation_profile,
                        "review": route.reviewer_profile,
                        "writable_paths": task.writable_paths,
                        "exclusive_resources": task.exclusive_resources,
                    }
                )
            output.append({"wave": index, "tasks": tasks})
        return output

    def resume_decisions(self) -> list[dict[str, object]]:
        output: list[dict[str, object]] = []
        for task_id in self.plan.task_ids:
            state = self.store.load(task_id)
            decision = decide_resume(state, self.tasks[task_id].max_attempts)
            output.append(
                {
                    "task_id": task_id,
                    "state": state.state,
                    "stage": decision.stage,
                    "should_execute": decision.should_execute,
                    "reason": decision.reason,
                }
            )
        return output

    def _scope_check(self, task: TaskSpec, worktree: Path, base_commit: str) -> list[str]:
        cp = git(worktree, "diff", "--name-only", base_commit, "--")
        changed = [line.strip() for line in cp.stdout.splitlines() if line.strip()]
        from fnmatch import fnmatch

        violations = [
            p
            for p in changed
            if not any(
                fnmatch(p, rule) or p == rule.removesuffix("/**")
                for rule in task.writable_paths
            )
        ]
        return violations

    def _stored_base_rejection_reason(self, base_commit: str) -> str | None:
        """Return why a persisted base is unsafe, or None for a verified commit."""
        if base_commit == getattr(self.plan, "base_ref", None):
            return "the value matches the plan's symbolic base_ref"
        if _FULL_COMMIT_HASH(base_commit) is None:
            return "the value is not a full 40-hex commit hash"
        if git(self.root, "cat-file", "-e", f"{base_commit}^{{commit}}", check=False).returncode:
            return "the commit does not resolve in the repository"
        return None

    def _implement_one(
        self, task_id: str, wave_index: int, base_commit: str, dry_run: bool
    ) -> TaskRuntimeState:
        task = self.tasks[task_id]
        state = self.store.load(task_id)
        decision = decide_resume(state, task.max_attempts)
        if not decision.should_execute:
            return state
        route = route_task(task, self.routing)
        state.wave = wave_index
        state.implementation_profile = route.implementation_profile
        state.reviewer_profile = route.reviewer_profile
        if dry_run:
            state.state = "ready"
            self.store.save(state)
            return state
        if decision.stage != "integration" and state.base_commit:
            reason = self._stored_base_rejection_reason(state.base_commit)
            if reason:
                stale_base = state.base_commit
                state.base_commit = base_commit
                state.errors.append(
                    "Rejected persisted base_commit "
                    f"{stale_base!r}; substituted wave-start base {base_commit!r}: {reason}"
                )
                # Persist the audit record before any worktree can be created.
                self.store.save(state)
        elif decision.stage == "implementation":
            state.base_commit = base_commit
        task_base_commit = state.base_commit or base_commit

        if decision.stage == "integration":
            return state

        if decision.stage == "review":
            worktree = Path(state.worktree) if state.worktree else self.manager.task_path(task_id)
            if not worktree.is_dir():
                state.errors.append("review resume worktree is unavailable")
                self.store.save(state)
                return state
            state.attempts += 1
            return self._review_one(task, state, route, worktree, task_base_commit)

        paths = self.manager.create_task(task_id, task_base_commit)
        state.worktree = str(paths.task)
        state.branch = paths.task_branch
        state.state = "worktree_created"
        self.store.save(state)

        state.state = "implementing"
        state.stage = "implementation"
        state.last_error_category = None
        state.attempts += 1
        self._register_process(state, "implementation")
        self.store.save(state)
        result = run_agent(
            self.root,
            self.plan.plan_id,
            task,
            route,
            paths.task,
            "implementation",
            task_base_commit,
        )
        state.logs = deduplicate_log_paths(
            state.logs, (result.stdout_path, result.stderr_path, result.final_path)
        )
        self._heartbeat_and_clear_process(state)
        if result.returncode:
            state.state = "implementation_failed"
            state.errors.append(f"implementation exit {result.returncode}")
            category = classify_agent_failure(
                result.returncode,
                _captured_text(result.stdout_path),
                _captured_text(result.stderr_path),
                _result_present(result.final_path),
            )
            state.last_error_category = (
                category or ProviderErrorCategory.UNKNOWN_AGENT_FAILURE
            ).value
            self.store.save(state)
            return state

        state.state = "deterministic_checks"
        self.store.save(state)
        tests = run_test_commands(task, paths.task)
        failed = [cmd for cmd, rc in tests if rc]
        if failed:
            state.state = "verification_failed"
            state.errors.append("Task tests failed: " + "; ".join(failed))
            state.last_error_category = ProviderErrorCategory.DETERMINISTIC_TEST_FAILURE.value
            self.store.save(state)
            return state

        violations = self._scope_check(task, paths.task, task_base_commit)
        if violations:
            state.state = "scope_violation"
            state.errors += violations
            self.store.save(state)
            return state

        git(paths.task, "add", "--", *task.writable_paths)
        if git(paths.task, "diff", "--cached", "--quiet", check=False).returncode != 0:
            git(paths.task, "commit", "-m", f"{task.task_id}: {task.title}")
        state.implementation_commit = git(paths.task, "rev-parse", "HEAD").stdout.strip()
        state.state = "review_pending"
        state.stage = "review"
        self.store.save(state)

        return self._review_one(task, state, route, paths.task, task_base_commit)

    def _review_one(
        self,
        task: TaskSpec,
        state: TaskRuntimeState,
        route: Route,
        worktree: Path,
        base_commit: str,
    ) -> TaskRuntimeState:
        state.state = "reviewing"
        state.stage = "review"
        state.last_error_category = None
        self._register_process(state, "review")
        self.store.save(state)
        review = run_agent(
            self.root, self.plan.plan_id, task, route, worktree, "review", base_commit
        )
        state.logs = deduplicate_log_paths(
            state.logs, (review.stdout_path, review.stderr_path, review.final_path)
        )
        self._heartbeat_and_clear_process(state)
        if review.returncode:
            state.state = "review_failed"
            state.errors.append(f"review exit {review.returncode}")
            category = classify_agent_failure(
                review.returncode,
                _captured_text(review.stdout_path),
                _captured_text(review.stderr_path),
                _result_present(review.final_path),
            )
            state.last_error_category = (
                category or ProviderErrorCategory.UNKNOWN_AGENT_FAILURE
            ).value
            self.store.save(state)
            return state
        try:
            verdict = _review_verdict(review.final_path, task.task_id)
        except Exception as exc:
            state.state = "review_failed"
            state.errors.append(f"invalid review result: {exc}")
            state.last_error_category = ProviderErrorCategory.INVALID_STRUCTURED_OUTPUT.value
            self.store.save(state)
            return state
        state.verdict = verdict
        state.state = "approved" if verdict.startswith("approved") else "changes_requested"
        state.last_error_category = (
            ProviderErrorCategory.REVIEW_CHANGES_REQUIRED.value
            if verdict == "changes_required"
            else None
        )
        self.store.save(state)
        return state

    def _integrate(self, task_id: str) -> TaskRuntimeState:
        state = self.store.load(task_id)
        if state.state != "approved" or not state.branch:
            return state
        integration = self.manager.integration_path
        state.state = "integrating"
        state.stage = "integration"
        self.store.save(state)
        cp = git(
            integration, "merge", "--no-ff", state.branch, "-m", f"Integrate {task_id}", check=False
        )
        if cp.returncode:
            git(integration, "merge", "--abort", check=False)
            state.state = "integration_conflict"
            state.errors.append(cp.stderr.strip())
            self.store.save(state)
            return state
        state.merge_commit = git(integration, "rev-parse", "HEAD").stdout.strip()
        self.store.save(state)
        verify = subprocess.run(
            self.policy["full_verify_command"],
            cwd=integration,
            env=worktree_environment(integration),
            check=False,
        )
        if verify.returncode:
            # Keep merge commit for diagnosis; do not silently rewrite history.
            state.state = "verification_failed"
            state.errors.append("Full verification failed after merge")
            self.store.save(state)
            return state
        state.state = "closed"
        state.stage = None
        state.last_error_category = None
        self.store.save(state)
        self.manager.remove_task(task_id)
        return state

    def run(self, dry_run: bool = False) -> list[TaskRuntimeState]:
        errors = [x for x in self.validate() if x.startswith("error:")]
        if errors:
            raise OrchestrationError("; ".join(errors))
        integration = self.manager.ensure_integration(self.plan.base_ref) if not dry_run else None
        all_states: list[TaskRuntimeState] = []
        for wave_index, wave in enumerate(self.waves, start=1):
            base_commit = (
                self.plan.base_ref
                if dry_run
                else git(integration, "rev-parse", "HEAD").stdout.strip()
            )
            workers = min(len(wave), self.plan.max_parallel, self.policy["default_max_parallel"])
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {
                    pool.submit(
                        self._implement_one, task_id, wave_index, base_commit, dry_run
                    ): task_id
                    for task_id in wave
                }
                wave_states = [future.result() for future in as_completed(futures)]
            by_id = {s.task_id: s for s in wave_states}
            all_states.extend(wave_states)
            if dry_run:
                continue
            for task_id in self.plan.integration_order:
                if task_id in by_id and by_id[task_id].state == "approved":
                    self._integrate(task_id)
            blockers = [self.store.load(t) for t in wave if self.store.load(t).state != "closed"]
            if blockers:
                break
        final_states = [self.store.load(task_id) for task_id in self.plan.task_ids]
        if not dry_run and all(state.state == "closed" for state in final_states):
            write_completion_summary(self.root, self.plan)
        return final_states

    def status(self) -> list[dict]:
        output: list[dict] = []
        for task_id in self.plan.task_ids:
            state = self.store.load(task_id)
            item = state.to_dict()
            if state.process:
                try:
                    result = detect_stale(
                        ProcessDescriptor.from_dict(state.process), timedelta(hours=2)
                    )
                    item["stale_process"] = {"stale": result.stale, "reasons": list(result.reasons)}
                except (KeyError, TypeError, ValueError):
                    item["stale_process"] = {"stale": True, "reasons": ["invalid_descriptor"]}
            else:
                item["stale_process"] = None
            output.append(item)
        return output

    def write_completion_summary(self) -> tuple[Path, Path]:
        return write_completion_summary(self.root, self.plan)

    def cleanup(self, force: bool = False) -> None:
        for task_id in self.plan.task_ids:
            state = self.store.load(task_id)
            if force or state.state == "closed":
                self.manager.remove_task(task_id, force=force)
        self.manager.prune()
