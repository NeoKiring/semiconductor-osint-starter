# Functional Requirements

Initial (v1.0 / M1) functional requirement catalog. Each requirement states
input, output, normal behavior, error behavior, verification, failure state,
risk-tier impact, and whether it can trigger an R2 exception, per
`docs/requirements/README.md`.

ID scheme: `FR-<AREA>-<NNN>`. Areas: SRC (source registry), ING (ingestion /
Raw Vault), EVD (evidence), CLM (claim), NRM (normalization), MET (metric),
SIG (signal), HYP (hypothesis), RPT (report), GOV (task governance), REV
(independent review), INT (local integration). `FR-BOOT-001` (repository
diagnostics) is already defined in `REQUIREMENTS_INDEX.md` and is not
redefined here.

The Metric capability (`MET`) is the third stage of the
`Evidence -> Claim -> Metric -> Signal -> Hypothesis` pipeline referenced in
`docs/architecture/DOMAIN_RELATIONSHIPS.md`. Its machine-readable schema
(`schemas/metric.schema.json`) is not yet defined — that is tracked under
`contracts/tasks/TASK-0104-schema-baseline.yaml` — so the requirements below
describe the capability's contract ahead of that schema work, consistent with
how `docs/architecture/DOMAIN_RELATIONSHIPS.md` documents `metrics.yaml`
concepts before the machine-readable file is populated.

Field values reference `schemas/*.schema.json`, `AUTONOMY_POLICY.md`, and
`SECURITY_BOUNDARY.md` for enum and boundary definitions.

---

## Source registry

### FR-SRC-001 — Register a candidate source

- Priority: P0 · Milestone: M2
- Input: Publisher name, source type, access method, terms/robots references.
- Output: A `SourceDefinition` record with `status = candidate`.
- Normal behavior: A new candidate source is persisted with `qualification.decision_status = pending`.
- Error behavior: Missing publisher or access method is rejected at creation (schema validation), not stored partially.
- Verification: `schemas/source.schema.json` validation; `scripts/policy_check.py`.
- Failure state: Record remains absent; no partial/candidate record with missing required fields exists.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-SRC-001

### FR-SRC-002 — Record an AI source-qualification decision

- Priority: P0 · Milestone: M2
- Input: Candidate `SourceDefinition`; qualification signals (public access status, terms status, personal-data risk).
- Output: `qualification.decision_method = ai_policy`, `decision_status`, `qualified_by`, `qualified_at` set on the record.
- Normal behavior: When public access, terms, and personal-data risk are all clear, `status` moves to `qualified_manual` or `qualified_automated`.
- Error behavior: Any of public-access status, terms status, or personal-data risk is `ambiguous`/`possible`/unclear → decision is not made; source stays `candidate`.
- Verification: `docs/compliance/SOURCE_APPROVAL_POLICY.md` rule check; `scripts/policy_check.py`.
- Failure state: Source remains `candidate` indefinitely until re-evaluated; automated ingestion from it is blocked.
- Risk tier impact: R0/R1 for clear decisions.
- R2 trigger: Yes — ambiguous public status, terms, credentials, or personal-data risk requires a narrow human exception per `docs/governance/HUMAN_INTERVENTION_MATRIX.md`.
- Related use cases: UC-SRC-001

### FR-SRC-003 — Deny use of a suspended or terms-prohibited source

- Priority: P0 · Milestone: M2
- Input: A `SourceDefinition` with `qualification.terms_status = prohibited` or `status = suspended`/`retired`.
- Output: No Document import or automated access is permitted from the source.
- Normal behavior: Ingestion requests against a non-qualified source are refused before any fetch occurs.
- Error behavior: An ingestion attempt against a suspended/retired/prohibited source is logged and blocked, never silently skipped.
- Verification: `scripts/policy_check.py`; ingestion pre-check test.
- Failure state: No Document manifest is created; no bytes are written to the Raw Vault.
- Risk tier impact: R2 for the risk-factor classification — `qualification.terms_status = prohibited` is an explicit R2 value trigger (`governance/risk_policy.json` `r2_value_triggers.source_terms_status`); enforcing the resulting block described here is routine R0/R1 operation.
- R2 trigger: Yes, for classification of the `terms_status = prohibited` factor per `governance/risk_policy.json`. This is not an exception path for ingestion: no R2 human exception can authorize ingestion from a prohibited, suspended, or retired source — the deny in this requirement is unconditional.
- Related use cases: UC-SRC-001

## Ingestion / Raw Vault

### FR-ING-001 — Import a document into the immutable Raw Vault

- Priority: P0 · Milestone: M2
- Input: Document bytes (PDF, HTML, CSV, XLSX, JSON, image, text) from a qualified source.
- Output: A `DocumentManifest` (`schemas/document.schema.json`) with `content.sha256`, `content.byte_size`, `content.raw_path`.
- Normal behavior: Bytes are written once to Raw Vault storage outside Git; the manifest references the stored path and hash.
- Error behavior: Source not qualified, or required manifest fields missing → import is rejected before any write.
- Verification: `schemas/document.schema.json` validation; hash recomputation test.
- Failure state: No manifest and no Raw Vault object exist for a rejected import.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-ING-001

### FR-ING-002 — Compute and record a content hash for every document

- Priority: P0 · Milestone: M2
- Input: Stored document bytes.
- Output: `content.sha256` matching the pattern `^[0-9a-f]{64}$`.
- Normal behavior: SHA-256 is computed deterministically from the stored bytes at import time and stored on the manifest.
- Error behavior: Recomputed hash does not match the stored `content.sha256` → manifest is treated as corrupt and flagged, not silently trusted.
- Verification: Hash recomputation against Raw Vault content; `scripts/verify.py`.
- Failure state: Corrupt manifest is quarantined from downstream Evidence extraction.
- Risk tier impact: R0/R1; a mismatch may indicate tampering, which is a security-boundary concern.
- R2 trigger: No for detection; remediation involving deletion/overwrite of Raw Vault content is R2.
- Related use cases: UC-ING-001

### FR-ING-003 — Prevent duplicate or overwritten Raw Vault content

- Priority: P0 · Milestone: M2
- Input: A new import whose computed hash matches an existing manifest's `content.sha256`.
- Output: The existing manifest is reused; no second raw object is written.
- Normal behavior: Import is idempotent by content hash.
- Error behavior: An attempt to overwrite or delete existing Raw Vault bytes is refused.
- Verification: Duplicate-import test; `scripts/orchestration_check.py` writable-path checks.
- Failure state: N/A — operation is refused, prior state is preserved unchanged.
- Risk tier impact: R0/R1 for refusal; the underlying destructive action, if forced, is R2 (`destructive_change`).
- R2 trigger: Yes, only if an overwrite/delete is explicitly requested.
- Related use cases: UC-ING-001

## Evidence

### FR-EVD-001 — Extract Evidence with a document locator

- Priority: P0 · Milestone: M3
- Input: A Document manifest and an identified locator (page/section/cell/coordinate).
- Output: An `Evidence` record (`schemas/evidence.schema.json`) with `evidence_id`, `document_id`, `locator`, `raw_text`, `criticality`, `verification`.
- Normal behavior: `raw_text` is captured verbatim; `locator` has at least one property.
- Error behavior: No locator can be established → Evidence is not created; the failed attempt is logged, not fabricated.
- Verification: `schemas/evidence.schema.json` validation; extraction test fixtures under `fixtures/`.
- Failure state: No Evidence record exists for content that cannot be located.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-EVD-001

### FR-EVD-002 — Record verification status and method on every Evidence record

- Priority: P0 · Milestone: M3
- Input: Evidence record; verification activity performed (schema validation, deterministic recalculation, independent source/parser, human review).
- Output: `verification.status` and `verification.methods` populated.
- Normal behavior: New Evidence starts at `unreviewed` or `machine_validated` and progresses as additional verification methods are applied.
- Error behavior: `status` set without a corresponding entry in `methods` → rejected as schema-invalid.
- Verification: `schemas/evidence.schema.json` conditional validation; `tests/test_schemas.py`.
- Failure state: Evidence with an unsupported status transition is rejected, not silently accepted.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-EVD-001

### FR-EVD-003 — Require human review evidence for `human_verified` status

- Priority: P0 · Milestone: M3
- Input: Evidence record with `verification.status = human_verified`.
- Output: `verification.verified_by` and `verification.verified_at` populated, and `methods` contains `human_review`.
- Normal behavior: A human reviewer explicitly confirms the Evidence before this status is set.
- Error behavior: `human_verified` set without `verified_by`/`verified_at`/`human_review` method → schema validation fails and the record is rejected.
- Verification: `schemas/evidence.schema.json` `allOf`/`if`/`then` conditional; unit test.
- Failure state: Record cannot reach `human_verified` without the required fields; it remains at its prior status.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-EVD-001

## Claim

### FR-CLM-001 — Create a Claim referencing Evidence

- Priority: P0 · Milestone: M4
- Input: One or more `evidence_ids`; `claim_type`.
- Output: A `Claim` record (`schemas/claim.schema.json`) with `claim_id`, `claim_type`, `status = draft` or later, `evidence_ids`.
- Normal behavior: Claim is created referencing existing Evidence records.
- Error behavior: `evidence_ids` references a non-existent Evidence record → Claim creation fails.
- Verification: `schemas/claim.schema.json` validation; referential-integrity test.
- Failure state: No Claim is persisted when referenced Evidence is missing.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-CLM-001

### FR-CLM-002 — Enforce minimum Evidence for supported Claim status

- Priority: P0 · Milestone: M4
- Input: Claim with `status = evidence_supported` or `human_verified`.
- Output: `evidence_ids` has at least one entry.
- Normal behavior: Status can only advance past `draft` once supporting Evidence exists.
- Error behavior: Status set to `evidence_supported`/`human_verified` with an empty `evidence_ids` → rejected as schema-invalid.
- Verification: `schemas/claim.schema.json` conditional validation; `tests/test_schemas.py`.
- Failure state: Claim remains at `draft` until Evidence is attached.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-CLM-001

### FR-CLM-003 — Classify Claim type from the fixed taxonomy

- Priority: P0 · Milestone: M4
- Input: Claim content and supporting Evidence.
- Output: `claim_type` set to one of `confirmed_fact`, `secondary_report`, `observation`, `estimate`, `analytical_hypothesis`, `forecast`, `unverified_information`.
- Normal behavior: Classification follows the strength and independence of supporting Evidence.
- Error behavior: A value outside the fixed enum is rejected; no free-text claim types are permitted.
- Verification: `schemas/claim.schema.json` enum validation.
- Failure state: Claim creation fails until a valid `claim_type` is supplied.
- Risk tier impact: R0/R1. Presenting an `unverified_information` claim as a `confirmed_fact` violates the traceability invariant.
- R2 trigger: No.
- Related use cases: UC-CLM-001

## Normalization

### FR-NRM-001 — Normalize unit, currency, date, and fiscal-period values deterministically

- Priority: P0 · Milestone: M3
- Input: Evidence `raw_text` containing a measurement, monetary amount, date, or fiscal period.
- Output: `normalized_value`, `unit`, and/or `currency` populated on the Evidence record.
- Normal behavior: Rule-based (non-LLM) conversion produces the same `normalized_value` for the same `raw_text` and rule version on every run.
- Error behavior: No applicable deterministic rule exists for the detected format → value is left unnormalized rather than inferred.
- Verification: Golden-fixture regression test (`fixtures/golden`) comparing repeated runs.
- Failure state: `raw_text` is retained even when normalization is skipped; nothing is silently dropped.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-NRM-001

### FR-NRM-002 — Preserve raw_text alongside every normalized value

- Priority: P0 · Milestone: M3
- Input: Evidence record undergoing normalization.
- Output: `raw_text` unchanged; `normalized_value` stored as a separate field.
- Normal behavior: Normalization never mutates or discards the original captured text.
- Error behavior: Any code path that would overwrite `raw_text` with a normalized form is rejected in review.
- Verification: Immutability test asserting `raw_text` equality before/after normalization.
- Failure state: N/A — write is refused rather than partially applied.
- Risk tier impact: R0/R1; loss of `raw_text` would break the traceability invariant.
- R2 trigger: No.
- Related use cases: UC-NRM-001

## Metric

The Metric capability sits between Claim and Signal in the
`Evidence -> Claim -> Metric -> Signal -> Hypothesis` pipeline: it derives a
versioned, point-in-time-safe numeric value from one or more Claims/Evidence,
so that a Signal never computes its own ad hoc arithmetic over raw Claims.

### FR-MET-001 — Define a Metric with a stable identifier and calculation rule

- Priority: P0 · Milestone: M5
- Input: Metric name/definition, `calculation_rule_version`, unit, and the Claim/Evidence input fields it derives from.
- Output: A `MetricDefinition` record with `metric_id`, `definition`, `calculation_rule_version`, `unit`, `status = draft` or later.
- Normal behavior: A Metric cannot be created without a stated calculation rule and at least one referenced Claim/Evidence input field.
- Error behavior: A definition missing its calculation rule or input reference is rejected at creation, not stored partially.
- Verification: `MetricDefinition` schema validation (planned `schemas/metric.schema.json`, tracked under `TASK-0104-schema-baseline.yaml`); terminology check against `docs/architecture/DOMAIN_RELATIONSHIPS.md`.
- Failure state: No `MetricDefinition` record exists until required fields are complete.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-MET-001

### FR-MET-002 — Calculate Metric values deterministically from Claims/Evidence

- Priority: P0 · Milestone: M5
- Input: `MetricDefinition`; the referenced Claim(s)/Evidence `normalized_value`(s); `calculation_rule_version`.
- Output: A `MetricValue` with `metric_id`, `value`, `unit`, `as_of_date`, `calculation_rule_version`, `input_ids`.
- Normal behavior: The same inputs and the same `calculation_rule_version` always produce the same `value` — rule-based, non-LLM arithmetic only, the same invariant as `FR-NRM-001`/`NFR-DET-001`.
- Error behavior: A required input Claim/Evidence is missing, below the Metric's minimum verification threshold, or has no `normalized_value` → the `MetricValue` is not computed; the gap is recorded, never interpolated or estimated silently.
- Verification: Golden-fixture regression test (`fixtures/golden`); repeated-run diff, same pattern as `NFR-DET-001`.
- Failure state: No `MetricValue` is persisted for the unresolved `as_of_date`; upstream Claim/Evidence remain unchanged.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-MET-001

### FR-MET-003 — Version every Metric calculation-rule change

- Priority: P0 · Milestone: M5
- Input: A change to a `MetricDefinition`'s calculation logic (formula, input mapping, unit conversion).
- Output: A new `calculation_rule_version` value; prior `MetricValue` records retain the `calculation_rule_version` they were computed under.
- Normal behavior: Changing how a Metric is calculated never rewrites previously published `MetricValue` records in place; it produces a new version lineage instead.
- Error behavior: An in-place edit of a `MetricValue.value` without a corresponding `calculation_rule_version` bump is rejected, mirroring `NFR-IMM-001`/`NFR-PIT-001`.
- Verification: Version-lineage test comparing `MetricValue` history across rule versions; `scripts/verify.py` repeated-run diff.
- Failure state: `MetricValue` history remains append-only; the offending write is refused.
- Risk tier impact: R0/R1; forcing a retroactive rewrite of a published `MetricValue` is `destructive_change` (R2).
- R2 trigger: Yes, only for an explicit, justified retroactive-correction exception.
- Related use cases: UC-MET-001

### FR-MET-004 — Evaluate Metrics point-in-time using only information available as of the evaluation date

- Priority: P0 · Milestone: M5
- Input: A `MetricValue` request for a given `as_of_date`; the Claim/Evidence inputs available at that date, each carrying an information-availability (publication/knowledge/vintage) timestamp.
- Output: A `MetricValue` computed only from inputs whose availability timestamp is on or before `as_of_date`; later-arriving or later-revised inputs are excluded.
- Normal behavior: Inputs are filtered by information-availability time before calculation, not by the input's own subject/reporting period; a later revision of an input becomes a new, separately timestamped record rather than mutating the value already used for a past `as_of_date`.
- Error behavior: A calculation that used an input whose availability timestamp is after `as_of_date` (future-data leakage) fails the PIT check and is rejected/flagged, never silently included.
- Verification: `NFR-PIT-001`/`NFR-PIT-002` PIT regression test against a frozen fixture snapshot, including a dedicated future-data-leakage test asserting that recomputation with a later snapshot does not change a past `as_of_date` `MetricValue`.
- Failure state: `MetricValue` for the affected `as_of_date` is withheld/flagged pending correction; earlier valid `MetricValue`s are unaffected.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-MET-001

## Signal

### FR-SIG-001 — Define a Signal with a falsifiable causal hypothesis

- Priority: P1 · Milestone: M7
- Input: `causal_hypothesis`, `inputs`, `expected_lag`, `alternative_explanations`, `invalidation_conditions`.
- Output: A `SignalDefinition` record (`schemas/signal.schema.json`) with `lifecycle_status = idea` or `candidate`.
- Normal behavior: Signal cannot be created without at least one alternative explanation and one invalidation condition.
- Error behavior: `alternative_explanations` or `invalidation_conditions` empty → schema validation fails.
- Verification: `schemas/signal.schema.json` `minItems` validation.
- Failure state: Signal is not persisted until falsifiability fields are complete.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-SIG-001

### FR-SIG-002 — Gate Signal lifecycle promotion behind quality gates

- Priority: P1 · Milestone: M7
- Input: Signal at a given `lifecycle_status`; backtest/shadow results; independent review verdict.
- Output: `lifecycle_status` advances one step (`idea` → `candidate` → `research_only` → `shadow_validated` → `approved_supporting_signal`).
- Normal behavior: Promotion requires passing the quality gate defined for that transition (e.g., shadow validation before approval).
- Error behavior: Attempted skip of a gate (e.g., `idea` directly to `approved_supporting_signal`) is rejected.
- Verification: Lifecycle-transition test; independent review verdict record.
- Failure state: Signal remains at its current status until the gate is satisfied.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-SIG-001

### FR-SIG-003 — Prohibit automated trading use of any Signal

- Priority: P0 · Milestone: M7
- Input: Signal `prohibited_uses` and any downstream consumer of `approved_supporting_signal` output.
- Output: No Signal output is wired to automated order placement.
- Normal behavior: Signals remain advisory input to a human investment decision.
- Error behavior: Any integration path connecting a Signal to automated trade execution is refused at design/review time, not just flagged.
- Verification: `scripts/policy_check.py`; architecture review against `NON_GOALS.md`.
- Failure state: N/A — denied action, not a recoverable failure state.
- Risk tier impact: Denied (equivalent to R3-class prohibition per `AUTONOMY_POLICY.md`), not an R2 exception.
- R2 trigger: No — cannot be approved even as an exception.
- Related use cases: UC-SIG-001

## Hypothesis

### FR-HYP-001 — Track a dated, falsifiable Investment Hypothesis

- Priority: P1 · Milestone: M7
- Input: `statement`, `as_of_date`, `invalidation_conditions`.
- Output: An `InvestmentHypothesis` record (`schemas/hypothesis.schema.json`) with `status = draft`.
- Normal behavior: Hypothesis cannot be created without at least one invalidation condition.
- Error behavior: `invalidation_conditions` empty → schema validation fails.
- Verification: `schemas/hypothesis.schema.json` `minItems` validation.
- Failure state: Hypothesis is not persisted until it is falsifiable.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-HYP-001

### FR-HYP-002 — Link Hypothesis to supporting and contradicting Signals

- Priority: P1 · Milestone: M7
- Input: `supporting_signal_ids`, `contradicting_signal_ids` referencing existing Signals.
- Output: Hypothesis record with both link arrays maintained as Signal evaluations complete.
- Normal behavior: Links are updated incrementally; a Signal may appear in only one of the two arrays at a time.
- Error behavior: Reference to a non-existent `signal_id` is rejected.
- Verification: Referential-integrity test.
- Failure state: Link update is refused; existing arrays remain unchanged.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-HYP-001

### FR-HYP-003 — Update Hypothesis status on invalidation

- Priority: P1 · Milestone: M7
- Input: Hypothesis with an `invalidation_condition` that is met by new Evidence/Signals.
- Output: `status` transitions to `weakened` or `invalidated`.
- Normal behavior: Status transition is recorded with the triggering condition, preserving history rather than deleting the record.
- Error behavior: An invalidated Hypothesis is not silently left `active`.
- Verification: Status-transition test against `invalidation_conditions`.
- Failure state: N/A — record is retained at `retired` rather than removed.
- Risk tier impact: R0/R1. Using an invalidated Hypothesis for an actual investment decision is outside automation (human judgment boundary).
- R2 trigger: No.
- Related use cases: UC-HYP-001

## Report

### FR-RPT-001 — Generate a report in a supported local format

- Priority: P1 · Milestone: M9
- Input: Claims, Signals, and Hypotheses with sufficient verification status.
- Output: A report file in Markdown, HTML, CSV, JSON, or Excel format, stored locally.
- Normal behavior: Report generation reads only from verified/traceable records.
- Error behavior: Requested output format is unsupported → generation fails with an explicit error, not a silent fallback format.
- Verification: Report-rendering test per format; `scripts/verify.py`.
- Failure state: No report file is written on generation failure.
- Risk tier impact: R0/R1 for local generation.
- R2 trigger: Yes, only for external publication of the generated report (`public_repository_exposure`, `release_or_deployment`).
- Related use cases: UC-RPT-001

### FR-RPT-002 — Trace every material report statement to Evidence

- Priority: P0 · Milestone: M9
- Input: Report statement derived from a Claim/Signal/Hypothesis.
- Output: Statement carries a reference to the underlying Evidence locator(s).
- Normal behavior: Report renderer refuses to include a material statement lacking a traceable Evidence chain.
- Error behavior: Statement without traceable Evidence is flagged/excluded rather than rendered as fact.
- Verification: Traceability check comparing report output against the Evidence ledger.
- Failure state: Statement is omitted from the rendered report; report generation still succeeds for the remaining content.
- Risk tier impact: R0/R1; violates the traceability success condition in `PROJECT_CHARTER.md` if bypassed.
- R2 trigger: No.
- Related use cases: UC-RPT-001

## Task governance

### FR-GOV-001 — Create a Task Contract with a valid risk classification

- Priority: P0 · Milestone: M1
- Input: Scoped unit of work, its dependencies, and writable paths.
- Output: A Task Contract (per `contracts/tasks/*.yaml`) with `risk.tier`, `risk_factors`, `dependencies`, `writable_paths`, `forbidden_paths`, `acceptance_criteria`.
- Normal behavior: Every field required by the contract schema is populated before authorization.
- Error behavior: A Task Contract missing `risk.tier` or `risk_factors` cannot be authorized.
- Verification: `scripts/orchestration_check.py`; `python scripts/parallel_orchestrator.py validate`.
- Failure state: Task remains unauthorized and does not enter a Wave.
- Risk tier impact: Determined per-task by `risk_factors`.
- R2 trigger: Yes, only if a `risk_factors` entry matches an R2 boolean or value trigger defined in `governance/risk_policy.json` (e.g. `credentials_required`, `destructive_change`, or `remote_operation` in `{protected_branch, default_branch, tag, release, deployment}`). A pre-registered trusted private task-branch push (`remote_operation = trusted_task_branch`) is R1 per `AUTONOMY_POLICY.md` §2.C and does not trigger R2.
- Related use cases: UC-GOV-001

### FR-GOV-002 — Authorize R0/R1 tasks without human approval

- Priority: P0 · Milestone: M1
- Input: Task Contract with `risk.tier` in `{R0, R1}` per `governance/risk_policy.json`. For R1 this does not require every `risk_factors` entry to be false/clear — e.g. a pre-registered trusted private task-branch push (`remote_operation = trusted_task_branch`) is R1, not R2, even though `remote_operation` is not `none`.
- Output: `authorization.mode = ai_autonomous`, `authorization.state = authorized`.
- Normal behavior: Claude authorizes the task directly; no human approval step is inserted.
- Error behavior: A task with a `risk_factors` entry matching an R2/R3 trigger in `governance/risk_policy.json` is never auto-authorized.
- Verification: `python scripts/parallel_orchestrator.py validate`; `AUTONOMY_POLICY.md` conformance test.
- Failure state: Task stays in `pending`/unauthorized state.
- Risk tier impact: R0/R1 by definition.
- R2 trigger: No (this requirement only covers the R0/R1 path).
- Related use cases: UC-GOV-001

### FR-GOV-003 — Escalate R2 conditions to a narrow human exception

- Priority: P0 · Milestone: M1
- Input: Task Contract or in-flight action with a `risk_factors` entry matching an R2 boolean trigger (e.g., `credentials_required`, `destructive_change`, `release_or_deployment`) or R2 value trigger (e.g., `source_public_status = ambiguous`, `remote_operation` in `{protected_branch, default_branch, tag, release, deployment}`) per `governance/risk_policy.json`. `remote_operation = trusted_task_branch` is explicitly excluded — it is R1, not R2, per `AUTONOMY_POLICY.md` §2.C.
- Output: An R2 exception record; unrelated R0/R1 work continues unaffected.
- Normal behavior: Only the specific R2 action is blocked pending human decision; the rest of the DAG proceeds.
- Error behavior: Treating an R2 condition as R0/R1 (misclassification) is a policy violation caught by validation, not a silent pass-through.
- Verification: `scripts/policy_check.py`; `docs/governance/HUMAN_INTERVENTION_MATRIX.md` conformance.
- Failure state: Action remains blocked until a human exception decision is recorded.
- Risk tier impact: R2.
- R2 trigger: Yes — this requirement defines the escalation path itself.
- Related use cases: UC-GOV-001

### FR-GOV-004 — Enforce non-overlapping writable paths within a Wave

- Priority: P0 · Milestone: M1
- Input: Set of Task Contracts proposed for the same execution Wave.
- Output: A validated Wave where no two Tasks share a `writable_paths` entry or `exclusive_resources` entry.
- Normal behavior: Orchestrator computes path/resource intersection before dispatching a Wave.
- Error behavior: Overlap detected → conflicting Task is deferred to a later Wave; Wave is not dispatched with the conflict present.
- Verification: `python scripts/parallel_orchestrator.py waves --plan <PLAN>`; `scripts/orchestration_check.py`.
- Failure state: Wave dispatch is withheld until the DAG is adjusted.
- Risk tier impact: R0/R1. A parallelism conflict is never a human-approval issue per `CLAUDE.md`.
- R2 trigger: No.
- Related use cases: UC-PAR-001

## Independent review

### FR-REV-001 — Produce an independent review verdict from a different provider/model

- Priority: P0 · Milestone: M1
- Input: Implementation branch diffed against its recorded base commit.
- Output: A `review-result` record (`schemas/review-result.schema.json`) with `task_id`, `verdict`, `summary`, `blocking_findings`, `non_blocking_findings`, `tests_assessed`.
- Normal behavior: Reviewer belongs to a different model/provider profile than the implementer and does not edit implementation files.
- Error behavior: Reviewer profile matches the implementer's profile → review is invalid and must be reassigned; this is caught before the verdict is accepted.
- Verification: `schemas/review-result.schema.json` validation; reviewer-profile check in orchestration.
- Failure state: No accepted verdict exists; Task cannot proceed to integration.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-REV-001

### FR-REV-002 — Block integration on any blocking finding

- Priority: P0 · Milestone: M1
- Input: `review-result.blocking_findings`.
- Output: Integration proceeds only when `blocking_findings` is empty and `verdict` is `approved` or `approved_with_non_blocking_findings`.
- Normal behavior: Non-empty `blocking_findings` halts the Task before it enters the Integration Queue.
- Error behavior: An attempt to merge despite non-empty `blocking_findings` is rejected by the orchestrator.
- Verification: `python scripts/parallel_orchestrator.py status --plan <PLAN>`; integration pre-check.
- Failure state: Task remains outside the Integration Queue until findings are resolved and re-reviewed.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-REV-001

## Local integration

### FR-INT-001 — Serialize merges through a single Integration Queue

- Priority: P0 · Milestone: M1
- Input: Approved Tasks ready for local integration.
- Output: Tasks are merged one at a time in queue order onto the integration branch.
- Normal behavior: No two Tasks are merged concurrently; workers never merge from their own worktrees.
- Error behavior: A direct merge attempt from a worker worktree is rejected per `CLAUDE.md` prohibitions.
- Verification: `python scripts/parallel_orchestrator.py status --plan <PLAN>`; merge-order audit.
- Failure state: Out-of-order or concurrent merge attempt is refused; queue order is preserved.
- Risk tier impact: R0/R1 for local merge.
- R2 trigger: No for local merge and for a push to a pre-registered trusted private task branch (R1 per `AUTONOMY_POLICY.md` §2.C). Pushing to, or changing, a protected/default branch, tag, release, or deployment remains R2 per `governance/risk_policy.json`.
- Related use cases: UC-INT-001

### FR-INT-002 — Re-run deterministic verification on every merge

- Priority: P0 · Milestone: M1
- Input: Post-merge repository state.
- Output: `python scripts/verify.py` (or equivalent) passes before the next Task is dispatched.
- Normal behavior: Verification runs automatically after each merge in the Integration Queue.
- Error behavior: Verification failure halts the queue; the next Task is not merged until resolved.
- Verification: `scripts/verify.py` exit code; CI/local log.
- Failure state: Integration branch is left at the last known-good verified state; failing merge is investigated via `recover`.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-INT-001
