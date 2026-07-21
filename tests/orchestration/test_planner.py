from __future__ import annotations

import unittest
from pathlib import Path

from semiconductor_osint.orchestration.models import PlanSpec, TaskSpec
from semiconductor_osint.orchestration.planner import build_waves, load_tasks, validate_plan

ROOT = Path(__file__).resolve().parents[2]


def task_spec(
    task_id: str,
    *,
    depends_on: tuple[str, ...] = (),
    writable_paths: tuple[str, ...] = ("tests/**",),
    priority: str = "P0",
) -> TaskSpec:
    return TaskSpec(
        task_id=task_id,
        title=task_id,
        priority=priority,
        depends_on=depends_on,
        writable_paths=writable_paths,
        forbidden_paths=(),
        exclusive_resources=(),
        task_type="test",
        complexity="medium",
        requested_profile="codex-terra-implementer",
        requested_reviewer_profile="sonnet5-code-reviewer",
        timeout_seconds=60,
        max_attempts=1,
        test_commands=(),
        contract_path=Path(f"contracts/tasks/{task_id}.yaml"),
    )


def plan_spec(task_ids: tuple[str, ...]) -> PlanSpec:
    return PlanSpec(
        plan_id="PLAN-TEST",
        title="Test plan",
        base_ref="HEAD",
        integration_branch="ai/integration/plan-test",
        max_parallel=3,
        task_ids=task_ids,
        integration_order=task_ids,
        path=Path("orchestration/plans/PLAN-TEST.json"),
    )


class PlannerTests(unittest.TestCase):
    def test_harness_hardening_plan_has_audited_eleven_task_order(self) -> None:
        plan = PlanSpec.load(ROOT / "orchestration/plans/PLAN-0002-harness-hardening.json")
        expected = (
            "TASK-0201-existing-fixes-regression",
            "TASK-0202-attempt-logs-atomic-results",
            "TASK-0203-task-resolution-state-schema",
            "TASK-0204-provider-errors-stage-resume",
            "TASK-0205-stale-process-recovery",
            "TASK-0207-resume-stage-disambiguation",
            "TASK-0209-dry-run-base-isolation",
            "TASK-0210-dry-run-base-isolation-v2",
            "TASK-0208-completion-summary-fixes",
            "TASK-0211-completion-summary-finalization",
            "TASK-0206-plan-completion-summary",
        )
        self.assertEqual(plan.task_ids, expected)
        self.assertEqual(plan.integration_order, expected)

    def test_bootstrap_plan_is_valid(self) -> None:
        plan = PlanSpec.load(ROOT / "orchestration/plans/PLAN-0001-bootstrap.json")
        tasks = load_tasks(ROOT, plan)
        self.assertFalse([i for i in validate_plan(ROOT, plan, tasks) if i.severity == "error"])

    def test_bootstrap_has_parallel_first_wave_and_serial_schema_wave(self) -> None:
        plan = PlanSpec.load(ROOT / "orchestration/plans/PLAN-0001-bootstrap.json")
        tasks = load_tasks(ROOT, plan)
        waves = build_waves(ROOT, plan, tasks)
        self.assertGreaterEqual(len(waves[0]), 2)
        self.assertEqual(["TASK-0104-schema-baseline"], waves[-1])

    def test_validate_plan_reports_a_dependency_cycle(self) -> None:
        task_ids = ("TASK-A", "TASK-B")
        tasks = {
            "TASK-A": task_spec("TASK-A", depends_on=("TASK-B",)),
            "TASK-B": task_spec("TASK-B", depends_on=("TASK-A",)),
        }

        issues = validate_plan(ROOT, plan_spec(task_ids), tasks)

        self.assertIn(
            "Dependency cycle: TASK-A -> TASK-B -> TASK-A",
            [issue.message for issue in issues],
        )

    def test_validate_plan_reports_a_missing_dependency(self) -> None:
        task_ids = ("TASK-A",)
        tasks = {"TASK-A": task_spec("TASK-A", depends_on=("TASK-MISSING",))}

        issues = validate_plan(ROOT, plan_spec(task_ids), tasks)

        self.assertIn(
            "TASK-A depends on missing TASK-MISSING",
            [issue.message for issue in issues],
        )

    def test_build_waves_separates_overlapping_writable_paths(self) -> None:
        task_ids = ("TASK-A", "TASK-B")
        tasks = {
            "TASK-A": task_spec("TASK-A", writable_paths=("src/package/**",)),
            "TASK-B": task_spec(
                "TASK-B",
                writable_paths=("src/package/module.py",),
                priority="P1",
            ),
        }

        waves = build_waves(ROOT, plan_spec(task_ids), tasks)

        self.assertEqual([["TASK-A"], ["TASK-B"]], waves)


if __name__ == "__main__":
    unittest.main()
