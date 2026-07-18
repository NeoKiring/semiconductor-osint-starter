from __future__ import annotations

import json
from collections.abc import Mapping
from copy import deepcopy
from datetime import date, datetime
from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker  # type: ignore[import-untyped]

ROOT = Path(__file__).resolve().parents[3]
SCHEMA_ROOT = ROOT / "schemas"


class SchemaValidationError(ValueError):
    """A core record violates its JSON Schema or a cross-record invariant."""


@cache
def load_schema(name: str) -> dict[str, Any]:
    """Load a schema by its short name (for example, ``evidence``)."""
    if not name or Path(name).name != name:
        raise ValueError(f"invalid schema name: {name!r}")
    filename = name if name.endswith(".schema.json") else f"{name}.schema.json"
    path = SCHEMA_ROOT / filename
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SchemaValidationError(f"unable to load schema {filename}: {exc}") from exc
    if not isinstance(value, dict):
        raise SchemaValidationError(f"schema {filename} must contain a JSON object")
    Draft202012Validator.check_schema(value)
    return value


def validate_record(schema_name: str, record: Mapping[str, Any]) -> None:
    """Validate one canonical record, including JSON Schema format checks."""
    validator = Draft202012Validator(
        load_schema(schema_name),
        format_checker=FormatChecker(),
    )
    errors = sorted(validator.iter_errors(record), key=lambda error: list(error.absolute_path))
    if errors:
        error = errors[0]
        location = ".".join(str(part) for part in error.absolute_path) or "<root>"
        raise SchemaValidationError(f"{schema_name} at {location}: {error.message}") from error


def upgrade_legacy_source(record: Mapping[str, Any]) -> dict[str, Any]:
    """Upgrade the starter's pre-M1 source fixture without mutating the input.

    The old ``review`` block did not represent a qualification decision. It is
    therefore converted to a conservative pending decision; no source is made
    eligible for ingestion by this compatibility operation.
    """
    upgraded = deepcopy(dict(record))
    if "qualification" in upgraded:
        return upgraded

    review = upgraded.pop("review", None)
    if not isinstance(review, Mapping):
        raise SchemaValidationError("source requires qualification or a legacy review block")
    if upgraded.get("status") != "candidate":
        raise SchemaValidationError("only legacy candidate sources can be upgraded safely")

    upgraded["qualification"] = {
        "decision_method": "ai_policy",
        "decision_status": "pending",
        "public_access_status": "ambiguous",
        "terms_status": "ambiguous",
        "personal_data_risk": review.get("personal_data_risk", "possible"),
        "qualified_by": None,
        "qualified_at": None,
        "next_review_at": review.get("next_review_at"),
    }
    audit_note = (
        "Legacy review metadata preserved during schema upgrade: "
        f"reviewed_by={review.get('reviewed_by')!s}, "
        f"last_reviewed_at={review.get('last_reviewed_at')!s}."
    )
    notes = upgraded.setdefault("notes", [])
    if not isinstance(notes, list):
        raise SchemaValidationError("legacy source notes must be an array")
    notes.append(audit_note)
    return upgraded


def validate_source_definition(
    record: Mapping[str, Any], *, allow_legacy: bool = False
) -> dict[str, Any]:
    """Return a validated canonical source, optionally upgrading the old fixture."""
    canonical = upgrade_legacy_source(record) if allow_legacy else deepcopy(dict(record))
    validate_record("source", canonical)
    return canonical


def _availability_date(value: str) -> date:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise SchemaValidationError(f"invalid information-availability timestamp: {value}") from exc
    return parsed.date()


def validate_metric_value(record: Mapping[str, Any]) -> None:
    """Validate a MetricValue's schema, input identity, and PIT boundary."""
    validate_record("metric", record)
    if record.get("record_type") != "metric_value":
        raise SchemaValidationError("expected a metric_value record")

    input_ids = list(record["input_ids"])
    recorded_input_ids = [item["input_id"] for item in record["inputs"]]
    if len(recorded_input_ids) != len(set(recorded_input_ids)):
        raise SchemaValidationError("metric inputs must not contain duplicate input_id values")
    if set(input_ids) != set(recorded_input_ids):
        raise SchemaValidationError("input_ids must exactly match inputs[].input_id")

    if record["status"] != "computed":
        return
    as_of_date = date.fromisoformat(record["as_of_date"])
    future_ids = [
        item["input_id"]
        for item in record["inputs"]
        if _availability_date(item["available_at"]) > as_of_date
    ]
    if future_ids:
        joined = ", ".join(sorted(future_ids))
        raise SchemaValidationError(f"future-data leakage for as_of_date: {joined}")


def validate_traceability(
    documents: list[Mapping[str, Any]],
    evidence: list[Mapping[str, Any]],
    claims: list[Mapping[str, Any]],
) -> None:
    """Validate the Document -> Evidence -> Claim reference chain."""
    for record in documents:
        validate_record("document", record)
    for record in evidence:
        validate_record("evidence", record)
    for record in claims:
        validate_record("claim", record)

    document_ids = {record["document_id"] for record in documents}
    evidence_ids = {record["evidence_id"] for record in evidence}
    missing_documents = {
        record["document_id"] for record in evidence if record["document_id"] not in document_ids
    }
    missing_evidence = {
        evidence_id
        for record in claims
        for evidence_id in record["evidence_ids"]
        if evidence_id not in evidence_ids
    }
    if missing_documents:
        raise SchemaValidationError(
            f"evidence references missing documents: {', '.join(sorted(missing_documents))}"
        )
    if missing_evidence:
        raise SchemaValidationError(
            f"claims reference missing evidence: {', '.join(sorted(missing_evidence))}"
        )
