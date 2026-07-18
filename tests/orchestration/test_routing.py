from __future__ import annotations

import unittest
from pathlib import Path

from semiconductor_osint.orchestration.models import PlanSpec
from semiconductor_osint.orchestration.planner import load_tasks
from semiconductor_osint.orchestration.routing import load_routing, route_task

ROOT = Path(__file__).resolve().parents[2]


class RoutingTests(unittest.TestCase):
    def test_review_provider_differs_from_implementation_provider(self) -> None:
        plan = PlanSpec.load(ROOT / "orchestration/plans/PLAN-0001-bootstrap.json")
        tasks = load_tasks(ROOT, plan)
        policy = load_routing(ROOT)
        for task in tasks.values():
            with self.subTest(task=task.task_id):
                route = route_task(task, policy)
                self.assertNotEqual(route.implementation_provider, route.reviewer_provider)

    def test_domain_routes_to_sonnet_and_openai_review(self) -> None:
        plan = PlanSpec.load(ROOT / "orchestration/plans/PLAN-0001-bootstrap.json")
        task = load_tasks(ROOT, plan)["TASK-0102-domain-glossary"]
        route = route_task(task, load_routing(ROOT))
        self.assertEqual("sonnet5-domain-implementer", route.implementation_profile)
        self.assertEqual("codex-sol-reviewer", route.reviewer_profile)


if __name__ == "__main__":
    unittest.main()
