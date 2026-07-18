from __future__ import annotations

import json
import unittest
from copy import deepcopy
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from semiconductor_osint.models import (
    SchemaValidationError,
    load_schema,
    validate_metric_value,
    validate_record,
    validate_source_definition,
    validate_traceability,
)

ROOT = Path(__file__).resolve().parents[2]


class SchemaBaselineTests(unittest.TestCase):
    def test_every_schema_is_a_valid_draft_2020_12_schema(self) -> None:
        for path in sorted((ROOT / "schemas").glob("*.schema.json")):
            with self.subTest(schema=path.name):
                schema = json.loads(path.read_text(encoding="utf-8"))
                Draft202012Validator.check_schema(schema)

    def test_existing_source_fixture_upgrades_without_becoming_qualified(self) -> None:
        fixture_path = ROOT / "source_registry/candidate/EXAMPLE_OFFICIAL_SOURCE.yaml"
        fixture = yaml.safe_load(fixture_path.read_text(encoding="utf-8"))
        original = deepcopy(fixture)

        canonical = validate_source_definition(fixture, allow_legacy=True)

        self.assertEqual(original, fixture, "compatibility upgrade must not mutate raw fixture")
        self.assertNotIn("review", canonical)
        self.assertEqual("candidate", canonical["status"])
        self.assertEqual("pending", canonical["qualification"]["decision_status"])
        self.assertEqual("ambiguous", canonical["qualification"]["terms_status"])
        self.assertEqual("possible", canonical["qualification"]["personal_data_risk"])

    def test_legacy_source_upgrade_preserves_explicit_personal_data_assessment(self) -> None:
        fixture_path = ROOT / "source_registry/candidate/EXAMPLE_OFFICIAL_SOURCE.yaml"
        fixture = yaml.safe_load(fixture_path.read_text(encoding="utf-8"))
        fixture["review"]["personal_data_risk"] = "none"

        canonical = validate_source_definition(fixture, allow_legacy=True)

        self.assertEqual("none", canonical["qualification"]["personal_data_risk"])

    def test_canonical_source_rejects_qualified_decision_without_audit_fields(self) -> None:
        source = {
            "schema_version": "1.0",
            "source_id": "OFFICIAL_SOURCE",
            "publisher": "Official Publisher",
            "source_type": "regulatory_disclosure",
            "status": "qualified_manual",
            "access": {"method": "manual_download", "automation_allowed": False},
            "qualification": {
                "decision_method": "ai_policy",
                "decision_status": "qualified",
                "public_access_status": "public",
                "terms_status": "clear",
                "personal_data_risk": "none",
                "qualified_by": None,
                "qualified_at": None,
            },
        }
        with self.assertRaises(SchemaValidationError):
            validate_source_definition(source)

    def test_human_verified_evidence_requires_human_review_audit(self) -> None:
        evidence = self._evidence()
        evidence["verification"] = {
            "status": "human_verified",
            "methods": ["schema_validation"],
        }
        with self.assertRaises(SchemaValidationError):
            validate_record("evidence", evidence)

        evidence["verification"].update(
            {
                "verified_by": None,
                "verified_at": None,
                "methods": ["schema_validation", "human_review"],
            }
        )
        with self.assertRaises(SchemaValidationError):
            validate_record("evidence", evidence)

    def test_normalized_evidence_requires_rule_version(self) -> None:
        evidence = self._evidence()
        evidence["normalized_value"] = 12.5
        with self.assertRaises(SchemaValidationError):
            validate_record("evidence", evidence)

    def test_metric_definition_requires_a_versioned_rule_and_input(self) -> None:
        definition = {
            "record_type": "metric_definition",
            "schema_version": "1.0",
            "metric_id": "SEM_SPOT_TO_CONTRACT",
            "definition": "Ratio of spot price to contract price.",
            "calculation_rule": "spot_price / contract_price",
            "calculation_rule_version": "1.0.0",
            "calculation_method": "deterministic_rule",
            "unit": "ratio",
            "input_fields": [
                {"input_type": "evidence", "field": "normalized_value"}
            ],
            "status": "draft",
        }
        validate_record("metric", definition)

        definition["input_fields"] = []
        with self.assertRaises(SchemaValidationError):
            validate_record("metric", definition)

        definition["input_fields"] = [
            {"input_type": "evidence", "field": "normalized_value"}
        ]
        del definition["calculation_method"]
        with self.assertRaises(SchemaValidationError):
            validate_record("metric", definition)

    def test_metric_value_rejects_future_data_leakage(self) -> None:
        value = self._metric_value()
        validate_metric_value(value)

        value["inputs"].append(
            {
                "input_id": "EVD-FUTURE",
                "input_type": "evidence",
                "available_at": "2026-07-16T00:00:00Z",
            }
        )
        value["input_ids"].append("EVD-FUTURE")
        with self.assertRaisesRegex(SchemaValidationError, "future-data leakage"):
            validate_metric_value(value)

    def test_document_evidence_claim_fixture_chain_is_traceable(self) -> None:
        documents = [
            {
                "schema_version": "1.0",
                "document_id": "DOC-001",
                "source_id": "OFFICIAL_SOURCE",
                "available_at": "2026-07-14T09:00:00Z",
                "fetched_at": "2026-07-14T09:05:00Z",
                "content": {
                    "mime_type": "text/html",
                    "sha256": "a" * 64,
                    "byte_size": 123,
                    "raw_path": "raw/aa/aaaaaaaa",
                },
            }
        ]
        evidence = [self._evidence()]
        claims = [
            {
                "schema_version": "1.0",
                "claim_id": "CLM-001",
                "claim_type": "confirmed_fact",
                "status": "evidence_supported",
                "as_of_date": "2026-07-14",
                "available_at": "2026-07-14T09:00:00Z",
                "evidence_ids": ["EVD-001"],
                "predicate": "reported_revenue",
                "value": 100,
            }
        ]
        validate_traceability(documents, evidence, claims)

        claims[0]["evidence_ids"] = ["EVD-MISSING"]
        with self.assertRaisesRegex(SchemaValidationError, "missing evidence"):
            validate_traceability(documents, evidence, claims)

    def test_metric_schema_is_registered(self) -> None:
        self.assertEqual("MetricRecord", load_schema("metric")["title"])

    @staticmethod
    def _evidence() -> dict[str, object]:
        return {
            "schema_version": "1.0",
            "evidence_id": "EVD-001",
            "document_id": "DOC-001",
            "available_at": "2026-07-14T09:00:00Z",
            "locator": {"section": "Results"},
            "raw_text": "Reported revenue was 100.",
            "criticality": "high",
            "verification": {
                "status": "machine_validated",
                "methods": ["schema_validation"],
            },
        }

    @staticmethod
    def _metric_value() -> dict[str, object]:
        return {
            "record_type": "metric_value",
            "schema_version": "1.0",
            "metric_value_id": "MV-001",
            "metric_id": "SEM_SPOT_TO_CONTRACT",
            "value": 1.25,
            "unit": "ratio",
            "as_of_date": "2026-07-15",
            "calculation_rule_version": "1.0.0",
            "input_ids": ["EVD-001"],
            "inputs": [
                {
                    "input_id": "EVD-001",
                    "input_type": "evidence",
                    "available_at": "2026-07-14T09:00:00Z",
                }
            ],
            "status": "computed",
        }


if __name__ == "__main__":
    unittest.main()
