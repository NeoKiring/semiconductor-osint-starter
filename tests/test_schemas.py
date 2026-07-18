from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SchemaTests(unittest.TestCase):
    def test_all_schemas_are_json(self) -> None:
        for path in sorted((ROOT / "schemas").glob("*.json")):
            with self.subTest(path=path.name):
                json.loads(path.read_text(encoding="utf-8"))

    def test_evidence_allows_cross_checked(self) -> None:
        schema = json.loads((ROOT / "schemas/evidence.schema.json").read_text(encoding="utf-8"))
        values = schema["properties"]["verification"]["properties"]["status"]["enum"]
        self.assertIn("cross_checked", values)

    def test_source_uses_qualification_not_legacy_approval(self) -> None:
        schema = json.loads((ROOT / "schemas/source.schema.json").read_text(encoding="utf-8"))
        values = schema["properties"]["status"]["enum"]
        self.assertIn("qualified_automated", values)
        self.assertNotIn("approved_automated", values)


if __name__ == "__main__":
    unittest.main()
