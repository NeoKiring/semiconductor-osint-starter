# Schemas

These are versioned architectural contracts for the auditable pipeline:

`Source -> Document -> Evidence -> Claim -> Metric -> Signal -> Hypothesis`

Records derived from source material carry information-availability timestamps
so point-in-time filtering is based on what was knowable at the evaluation date,
not merely on the subject period. `metric.schema.json` defines both immutable,
versioned metric definitions and the values calculated from them.

Canonical records must validate directly. The Python model adapter supports the
starter repository's pre-M1 source fixture by upgrading its legacy `review`
block in memory; the schema itself does not accept that deprecated shape.

Any future breaking change requires a schema-version and migration decision.

The placeholder `$id` domain `example.invalid` is deliberate and must be replaced only after a namespace decision.
