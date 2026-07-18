from __future__ import annotations

import unittest
from pathlib import Path

from semiconductor_osint.orchestration.models import PlanSpec
from semiconductor_osint.orchestration.planner import build_waves, load_tasks, validate_plan

ROOT = Path(__file__).resolve().parents[2]


class PlannerTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
