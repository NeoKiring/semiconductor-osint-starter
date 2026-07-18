from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from semiconductor_osint.doctor import REQUIRED_PATHS, required_failures, run_checks  # noqa: E402


class DoctorTests(unittest.TestCase):
    def test_current_repository_has_no_structural_failures(self) -> None:
        failures = required_failures(run_checks(ROOT))
        self.assertEqual([], failures)

    def test_missing_required_path_is_a_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            temp_path = Path(temp)
            results = run_checks(temp_path)
            failure_names = {item.name for item in required_failures(results)}
            self.assertIn(f"required:{REQUIRED_PATHS[0]}", failure_names)

    def test_schema_files_are_json(self) -> None:
        for relative in ("schemas/source.schema.json", "schemas/document.schema.json"):
            parsed = json.loads((ROOT / relative).read_text(encoding="utf-8"))
            self.assertEqual("object", parsed["type"])


if __name__ == "__main__":
    unittest.main()
