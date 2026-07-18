"""Schema-backed core record validation for the OSINT pipeline."""

from semiconductor_osint.models.schema_registry import (
    SchemaValidationError,
    load_schema,
    upgrade_legacy_source,
    validate_metric_value,
    validate_record,
    validate_source_definition,
    validate_traceability,
)

__all__ = [
    "SchemaValidationError",
    "load_schema",
    "upgrade_legacy_source",
    "validate_metric_value",
    "validate_record",
    "validate_source_definition",
    "validate_traceability",
]
