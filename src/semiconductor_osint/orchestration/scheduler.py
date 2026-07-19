from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import json
import subprocess
from typing import Iterable

from .execution import run_agent, run_test_commands, worktree_environment
from .models import PlanSpec, TaskRuntimeState, TaskSpec
from .planner import build_waves, load_tasks, validate_plan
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
_REVIEW_VERDICTS = {"approved", "approved_with_non_blocking_findings", "changes_required", "rejected"}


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


class ParallelScheduler:
    def __init__(self, root: Path, plan: PlanSpec) -> None:
        self.root = root
        self.plan = plan
        self.tasks = load_tasks(root, plan)
        self.routing = load_routing(root)
        self.policy = json.loads((root / "orchestration/policy.json").read_text(encoding="utf-8"))
        self.store = StateStore(root, plan.plan_id)
        self.manager = WorktreeManager(root, plan.plan_id, plan.integration_branch, self.policy["worktree_parent_name"])
        self.waves = build_waves(root, plan, self.tasks)

    def validate(self) -> list[str]:
        return [f"{i.severity}: {i.message}" for i in validate_plan(self.root, self.plan, self.tasks)]

    def describe(self) -> list[dict]:
        output = []
        for index, wave in enumerate(self.waves, start=1):
            tasks = []
            for task_id in wave:
                task = self.tasks[task_id]
                route = route_task(task, self.routing)
                tasks.append({
                    "task_id": task_id,
                    "implementation": route.implementation_profile,
                    "review": route.reviewer_profile,
                    "writable_paths": task.writable_paths,
                    "exclusive_resources": task.exclusive_resources,
                })
            output.append({"wave": index, "tasks": tasks})
        return output

    def _scope_check(self, task: TaskSpec, worktree: Path, base_commit: str) -> list[str]:
        cp = git(worktree, "diff", "--name-only", base_commit, "--")
        changed = [line.strip() for line in cp.stdout.splitlines() if line.strip()]
        from fnmatch import fnmatch
        violations = [p for p in changed if not any(fnmatch(p, rule) or p == rule.rstrip("/**") for rule in task.writable_paths)]
        return violations

    def _implement_one(self, task_id: str, wave_index: int, base_commit: str, dry_run: bool) -> TaskRuntimeState:
        task = self.tasks[task_id]
        state = self.store.load(task_id)
        if state.state == "closed":
            # PLAN-0002 bootstrap (PLAN-0001 remediation): never re-execute a closed Task.
            return state
        route = route_task(task, self.routing)
        state.wave = wave_index
        state.implementation_profile = route.implementation_profile
        state.reviewer_profile = route.reviewer_profile
        state.base_commit = base_commit
        if dry_run:
            state.state = "ready"
            self.store.save(state)
            return state

        paths = self.manager.create_task(task_id, base_commit)
        state.worktree = str(paths.task)
        state.branch = paths.task_branch
        state.state = "worktree_created"
        self.store.save(state)

        state.state = "implementing"
        state.attempts += 1
        self.store.save(state)
        result = run_agent(self.root, self.plan.plan_id, task, route, paths.task, "implementation", base_commit)
        state.logs += [str(result.stdout_path), str(result.stderr_path)]
        if result.returncode:
            state.state = "implementation_failed"
            state.errors.append(f"implementation exit {result.returncode}")
            self.store.save(state)
            return state

        state.state = "deterministic_checks"
        self.store.save(state)
        tests = run_test_commands(task, paths.task)
        failed = [cmd for cmd, rc in tests if rc]
        if failed:
            state.state = "verification_failed"
            state.errors.append("Task tests failed: " + "; ".join(failed))
            self.store.save(state)
            return state

        violations = self._scope_check(task, paths.task, base_commit)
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
        self.store.save(state)

        state.state = "reviewing"
        self.store.save(state)
        review = run_agent(self.root, self.plan.plan_id, task, route, paths.task, "review", base_commit)
        state.logs += [str(review.stdout_path), str(review.stderr_path), str(review.final_path)]
        if review.returncode:
            state.state = "review_failed"
            state.errors.append(f"review exit {review.returncode}")
            self.store.save(state)
            return state
        try:
            verdict = _review_verdict(review.final_path, task.task_id)
        except Exception as exc:
            state.state = "review_failed"
            state.errors.append(f"invalid review result: {exc}")
            self.store.save(state)
            return state
        state.verdict = verdict
        state.state = "approved" if verdict.startswith("approved") else "changes_requested"
        self.store.save(state)
        return state

    def _integrate(self, task_id: str) -> TaskRuntimeState:
        state = self.store.load(task_id)
        if state.state != "approved" or not state.branch:
            return state
        integration = self.manager.integration_path
        state.state = "integrating"
        self.store.save(state)
        cp = git(integration, "merge", "--no-ff", state.branch, "-m", f"Integrate {task_id}", check=False)
        if cp.returncode:
            git(integration, "merge", "--abort", check=False)
            state.state = "integration_conflict"
            state.errors.append(cp.stderr.strip())
            self.store.save(state)
            return state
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
            base_commit = self.plan.base_ref if dry_run else git(integration, "rev-parse", "HEAD").stdout.strip()
            workers = min(len(wave), self.plan.max_parallel, self.policy["default_max_parallel"])
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {
                    pool.submit(self._implement_one, task_id, wave_index, base_commit, dry_run): task_id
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
        return [self.store.load(task_id) for task_id in self.plan.task_ids]

    def status(self) -> list[dict]:
        return [self.store.load(task_id).to_dict() for task_id in self.plan.task_ids]

    def cleanup(self, force: bool = False) -> None:
        for task_id in self.plan.task_ids:
            state = self.store.load(task_id)
            if force or state.state == "closed":
                self.manager.remove_task(task_id, force=force)
        self.manager.prune()
