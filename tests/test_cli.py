from __future__ import annotations

import unittest

from semiconductor_osint.cli import main


class CliTests(unittest.TestCase):
    def test_doctor_command(self) -> None:
        self.assertEqual(0, main(["doctor"]))

    def test_policy_check_command(self) -> None:
        self.assertEqual(0, main(["policy-check"]))

    def test_orchestration_check_command(self) -> None:
        self.assertEqual(0, main(["orchestration-check"]))


if __name__ == "__main__":
    unittest.main()
