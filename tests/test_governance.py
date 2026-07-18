from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from semiconductor_osint.governance import (  # noqa: E402
    load_risk_policy,
    validate_all_tasks,
    validate_task_contract,
)


def contract(tier: str, factors: str, mode: str = "ai_autonomous", state: str = "authorized") -> str:
    return f"""
task_id: "TASK-X"
risk:
  tier: "{tier}"
risk_factors:
{factors}
authorization:
  mode: "{mode}"
  state: "{state}"
"""


class GovernanceTests(unittest.TestCase):
    def validate_text(self, content: str):
        policy = load_risk_policy(ROOT)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "task.yaml"
            path.write_text(content, encoding="utf-8")
            return validate_task_contract(path, policy)

    def test_repository_tasks_pass(self) -> None:
        results = validate_all_tasks(ROOT)
        self.assertTrue(results)
        self.assertEqual([], [e for r in results for e in r.errors])
        self.assertTrue(results[0].executable_without_human)

    def test_personal_data_cannot_be_r1(self) -> None:
        result = self.validate_text(contract(
            "R1",
            "  personal_or_sensitive_data: true\n"
            "  source_public_status: \"clear\"\n"
            "  source_terms_status: \"clear\"\n",
        ))
        self.assertTrue(any("under-classified" in e for e in result.errors))

    def test_unnecessary_r2_is_rejected(self) -> None:
        result = self.validate_text(contract(
            "R2",
            "  personal_or_sensitive_data: false\n"
            "  source_public_status: \"clear\"\n"
            "  source_terms_status: \"clear\"\n",
            mode="human_exception",
            state="pending",
        ))
        self.assertTrue(any("Unnecessary R2" in e for e in result.errors))

    def test_r3_cannot_be_downgraded(self) -> None:
        result = self.validate_text(contract(
            "R1",
            "  authentication_bypass: true\n"
            "  source_public_status: \"clear\"\n"
            "  source_terms_status: \"clear\"\n",
        ))
        self.assertTrue(any("R3 trigger" in e for e in result.errors))

    def test_bounded_signal_research_can_be_r1(self) -> None:
        result = self.validate_text(contract(
            "R1",
            "  production_operation: false\n"
            "  source_public_status: \"clear\"\n"
            "  source_terms_status: \"clear\"\n"
            "  remote_operation: \"none\"\n",
        ))
        self.assertEqual((), result.errors)
        self.assertTrue(result.executable_without_human)


if __name__ == "__main__":
    unittest.main()
