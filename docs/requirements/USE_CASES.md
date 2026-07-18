# Use Case Catalog

Scope: initial (v1.0) use-case catalog for the semiconductor OSINT investment
intelligence pipeline, per `PROJECT_CHARTER.md` and `SCOPE.md`. Each use case
states actor, goal, preconditions, main flow, alternate/error flow,
postconditions, risk-tier impact, and the functional requirements it drives.

Entity vocabulary follows `schemas/*.schema.json`: Source, Document, Evidence,
Claim, Signal, Hypothesis, review-result. It also includes Metric, the third
stage of the `Evidence -> Claim -> Metric -> Signal -> Hypothesis` pipeline
documented in `docs/architecture/DOMAIN_RELATIONSHIPS.md`, whose
machine-readable schema (`schemas/metric.schema.json`) is tracked under
`contracts/tasks/TASK-0104-schema-baseline.yaml` and is not yet defined.
Governance vocabulary follows `AUTONOMY_POLICY.md` and the Task Contract
schema in `contracts/tasks/`.

---

## UC-SRC-001 — Qualify a candidate source

- **Actor:** Claude (source qualification policy), Human (R2 exception only)
- **Goal:** Decide whether a candidate publisher may be used as an evidence source.
- **Trigger:** A new publisher is proposed for the source registry.
- **Preconditions:** Candidate source record exists with publisher, access method, and terms information.
- **Main flow:**
  1. Claude evaluates publisher identifiability, public access, terms clarity, and personal-data risk per `docs/compliance/SOURCE_APPROVAL_POLICY.md`.
  2. Claude sets `qualification.decision_method = ai_policy` and `decision_status = qualified` when all conditions are clear.
  3. Source status moves to `qualified_manual` or `qualified_automated`.
- **Alternate/error flow:**
  - Public status, terms, credentials, or personal-data risk are ambiguous → source remains `candidate`, an R2 human exception is recorded, unrelated work continues.
  - Terms are `prohibited` → source is set to `suspended`/`retired` and never qualified.
- **Postconditions:** Source record has a recorded `qualified_by`, `qualified_at`, and decision method; unqualified sources cannot be used for automated ingestion.
- **Risk tier impact:** R0/R1 for clear cases; R2 for ambiguous public status, terms, or personal-data risk.
- **Related requirements:** FR-SRC-001, FR-SRC-002, FR-SRC-003

## UC-ING-001 — Ingest a document into the Raw Vault

- **Actor:** Ingestion process (manual or approved automated fetch)
- **Goal:** Store a fetched document as an immutable, hashed, manifest-described artifact.
- **Trigger:** A document (PDF, HTML, CSV, XLSX, JSON, image, text) is imported from a qualified source.
- **Preconditions:** Source is `qualified_manual` or `qualified_automated`.
- **Main flow:**
  1. Document bytes are written once to the Raw Vault (outside Git).
  2. A `DocumentManifest` is created with `source_id`, `fetched_at`, `content.sha256`, `content.byte_size`, and `content.raw_path`.
  3. Manifest is persisted and becomes the addressable reference for downstream Evidence extraction.
- **Alternate/error flow:**
  - Source is not qualified → import is rejected.
  - A document with the same `sha256` already exists → the existing manifest is reused; no duplicate raw object or overwrite occurs.
  - Hash of stored bytes does not match the computed hash → import fails closed and is not registered.
- **Postconditions:** Raw Vault content is immutable; manifest is traceable to a qualified source.
- **Risk tier impact:** R0/R1. Deletion or overwrite of Raw Vault content is a destructive change and is R2.
- **Related requirements:** FR-ING-001, FR-ING-002, FR-ING-003

## UC-EVD-001 — Extract Evidence from a Document

- **Actor:** Evidence extraction process (AI-assisted or manual)
- **Goal:** Produce a traceable Evidence record with a precise document locator.
- **Trigger:** A qualified Document manifest is available for analysis.
- **Preconditions:** Document manifest exists in the Raw Vault.
- **Main flow:**
  1. A locator (page, section, cell, coordinate, or equivalent) is identified within the document.
  2. `raw_text` is captured verbatim; `normalized_value`, `unit`, and `currency` are populated when applicable.
  3. `criticality` (`low`/`medium`/`high`) and initial `verification.status` (`unreviewed` or `machine_validated`) are set.
  4. Evidence is persisted with a stable `evidence_id` referencing `document_id`.
- **Alternate/error flow:**
  - Locator cannot be established within the document → Evidence is not created; the extraction attempt is logged as a failure, not silently dropped.
  - Verification status is set to `human_verified` without a `human_review` method or `verified_by`/`verified_at` → record is rejected as schema-invalid.
- **Postconditions:** Every Evidence record resolves to exactly one Document and locator.
- **Risk tier impact:** R0/R1.
- **Related requirements:** FR-EVD-001, FR-EVD-002, FR-EVD-003

## UC-CLM-001 — Classify a Claim from Evidence

- **Actor:** Claim classification process (AI-assisted), Analyst (human review for `human_verified`)
- **Goal:** Convert one or more Evidence records into a typed, status-tracked Claim.
- **Trigger:** Sufficient Evidence exists to support a candidate statement about a subject entity.
- **Preconditions:** At least one Evidence record exists.
- **Main flow:**
  1. Claim is created with `claim_type` from the fixed taxonomy (`confirmed_fact`, `secondary_report`, `observation`, `estimate`, `analytical_hypothesis`, `forecast`, `unverified_information`).
  2. Claim references `evidence_ids`, and optionally `subject_entity_id`, `predicate`, `value`, `period`.
  3. `status` progresses from `draft` toward `evidence_supported` or `human_verified` as supporting Evidence accumulates.
- **Alternate/error flow:**
  - `status` is `evidence_supported` or `human_verified` with zero `evidence_ids` → rejected as schema-invalid.
  - Contradicting Evidence appears → Claim is set to `superseded` or `rejected` rather than silently overwritten.
- **Postconditions:** Every non-draft, non-rejected Claim is backed by traceable Evidence.
- **Risk tier impact:** R0/R1. Promotion of an unverified Claim to a factual report statement without evidence is a Non-Goal violation.
- **Related requirements:** FR-CLM-001, FR-CLM-002, FR-CLM-003

## UC-NRM-001 — Normalize a raw measurement

- **Actor:** Normalization process (deterministic, non-LLM)
- **Goal:** Convert a raw unit, currency, date, or fiscal-period value into a comparable normalized value without discarding provenance.
- **Trigger:** Evidence with a `raw_text` measurement is extracted.
- **Preconditions:** A normalization rule exists for the detected unit/currency/date/fiscal-period family.
- **Main flow:**
  1. `raw_text` is parsed using deterministic rules (no LLM-generated arithmetic).
  2. `normalized_value`, `unit`, and/or `currency` are computed and attached to the Evidence record alongside the untouched `raw_text`.
  3. Re-running normalization on the same `raw_text` and rule version produces an identical `normalized_value`.
- **Alternate/error flow:**
  - No applicable normalization rule exists → `normalized_value` is left unset; `raw_text` is retained; the record is not blocked from creation.
  - Normalization would require lossy inference (ambiguous unit) → value is left unnormalized rather than guessed.
- **Postconditions:** `raw_text` remains the source of truth; `normalized_value` is reproducible and rebuildable from it.
- **Risk tier impact:** R0/R1.
- **Related requirements:** FR-NRM-001, FR-NRM-002

## UC-MET-001 — Define and calculate a Metric from Claims/Evidence

- **Actor:** Metric calculation process (deterministic, non-LLM), Analyst (definition review)
- **Goal:** Produce a versioned, point-in-time-safe Metric value derived from qualified Claims/Evidence, completing the `Evidence -> Claim -> Metric -> Signal -> Hypothesis` pipeline.
- **Trigger:** A `MetricDefinition` references sufficient Claim/Evidence inputs for a given `as_of_date`.
- **Preconditions:** `MetricDefinition` exists with a calculation rule and referenced input fields; the required Claim/Evidence inputs have `normalized_value`s.
- **Main flow:**
  1. `MetricDefinition` is created with `metric_id`, calculation rule, `calculation_rule_version`, and referenced Claim/Evidence input fields.
  2. Inputs available as of the `as_of_date` (filtered by information-availability timestamp, not subject/reporting period) are selected.
  3. `MetricValue` is computed deterministically and persisted with `as_of_date`, `calculation_rule_version`, and `input_ids`.
- **Alternate/error flow:**
  - A required input is missing, unverified, or unnormalized → `MetricValue` is not computed; the gap is recorded, not interpolated.
  - An input's information-availability timestamp is after `as_of_date` → excluded as future-data leakage; if already used, the `MetricValue` is flagged as a PIT violation per `NFR-PIT-001`/`NFR-PIT-002`.
  - The calculation rule changes → a new `calculation_rule_version` is created; prior `MetricValue`s are retained unchanged.
- **Postconditions:** Every `MetricValue` is reproducible from its recorded inputs and rule version, and traceable back to its Claim/Evidence, without using information unavailable as of its `as_of_date`.
- **Risk tier impact:** R0/R1. Forcing a retroactive rewrite of a published `MetricValue` is `destructive_change` (R2).
- **Related requirements:** FR-MET-001, FR-MET-002, FR-MET-003, FR-MET-004

## UC-SIG-001 — Define and promote a Supporting Signal

- **Actor:** Signal researcher (AI-assisted), Claude (lifecycle gate)
- **Goal:** Define a causally-grounded, falsifiable supporting signal and move it through quality gates.
- **Trigger:** A candidate causal relationship between Evidence/Claim inputs and an outcome is proposed.
- **Preconditions:** `causal_hypothesis`, `inputs`, `expected_lag`, `alternative_explanations`, and `invalidation_conditions` can be stated.
- **Main flow:**
  1. Signal is created with `lifecycle_status = idea` or `candidate`.
  2. Signal progresses through `research_only` → `shadow_validated` → `approved_supporting_signal` only as quality gates (backtest, independent review) are satisfied.
  3. `prohibited_uses` explicitly excludes automated trade execution.
- **Alternate/error flow:**
  - `alternative_explanations` or `invalidation_conditions` is empty → Signal cannot leave `idea`/`candidate` status.
  - Live performance breaches an `invalidation_condition` → `lifecycle_status` moves to `degraded` or `retired`.
- **Postconditions:** No Signal reaches `approved_supporting_signal` without a stated invalidation path.
- **Risk tier impact:** R0/R1. Any signal enabling automated order placement is out of scope (Non-Goal) and is denied, not R2.
- **Related requirements:** FR-SIG-001, FR-SIG-002, FR-SIG-003

## UC-HYP-001 — Track an Investment Hypothesis

- **Actor:** Analyst (human), Signal researcher (AI-assisted)
- **Goal:** Maintain a falsifiable, dated investment hypothesis linked to supporting/contradicting Signals.
- **Trigger:** An analyst forms a thesis about an entity or theme.
- **Preconditions:** A `statement` and `as_of_date` can be recorded.
- **Main flow:**
  1. Hypothesis is created with `status = draft`, `invalidation_conditions` populated.
  2. As Signals are evaluated, `supporting_signal_ids`/`contradicting_signal_ids` are updated and `status` moves to `active`.
  3. `prior_probability`/`updated_probability` are updated as new Evidence arrives.
- **Alternate/error flow:**
  - An `invalidation_condition` is met → `status` moves to `weakened` or `invalidated`; the Hypothesis is not silently deleted.
- **Postconditions:** Hypothesis history remains auditable across status transitions.
- **Risk tier impact:** R0/R1. The Hypothesis record itself never triggers a trade; use for actual investment decisions is a human action outside automation.
- **Related requirements:** FR-HYP-001, FR-HYP-002, FR-HYP-003

## UC-RPT-001 — Generate a human-reviewed report

- **Actor:** Reporting process, Analyst (human reviewer/consumer)
- **Goal:** Produce a Markdown/HTML/CSV/JSON/Excel report whose material statements trace to Evidence.
- **Trigger:** A reporting cycle (monthly/quarterly) or ad hoc request occurs.
- **Preconditions:** Underlying Claims/Signals/Hypotheses exist with recorded Evidence.
- **Main flow:**
  1. Report content is assembled from Claims/Signals/Hypotheses with sufficient verification status.
  2. Every material statement carries a reference back to its Evidence locator(s).
  3. Report is rendered in one or more supported formats and stored locally.
- **Alternate/error flow:**
  - A statement has no traceable Evidence → it is flagged or excluded rather than presented as fact.
- **Postconditions:** Report is human-reviewable before any external use.
- **Risk tier impact:** R0/R1 for local generation; external publication of a report is R2 (`release_or_deployment`, `public_repository_exposure`).
- **Related requirements:** FR-RPT-001, FR-RPT-002

## UC-GOV-001 — Author and authorize a Task Contract

- **Actor:** Claude (Fable orchestrator)
- **Goal:** Decompose work into a Task Contract with a valid risk classification before any implementation starts.
- **Trigger:** New scoped work is identified on the project DAG.
- **Preconditions:** Plan and dependencies are known.
- **Main flow:**
  1. Claude creates a Task Contract with `risk.tier`, `risk_factors`, `dependencies`, `writable_paths`, `forbidden_paths`, and `acceptance_criteria`.
  2. Claude sets `authorization.mode = ai_autonomous` and `state = authorized` for R0/R1 tasks.
  3. Task proceeds to implementation without human approval.
- **Alternate/error flow:**
  - A `risk_factors` entry matches an R2 boolean or value trigger in `governance/risk_policy.json` (credentials, destructive change, security-boundary change, ambiguous/nonpublic source status, a protected-branch/default-branch/tag/release/deployment remote operation, public exposure, release/deployment, production, autonomy change, etc.) → authorization is withheld pending a narrow human exception. A pre-registered trusted private task-branch push (`remote_operation = trusted_task_branch`) is R1, not R2, per `AUTONOMY_POLICY.md` §2.C, and does not withhold authorization.
  - A `risk_factors` entry matches an `r3_boolean_triggers` entry in `governance/risk_policy.json` (`authentication_bypass`, `captcha_bypass`, `terms_circumvention`, `impersonation`, `private_account_access`, `personal_tracking`, `stolen_or_leaked_confidential_data`, `provenance_concealment`, `autonomous_trading`) → the Task Contract is refused, not merely withheld. Claude sets `authorization.state = denied` (never `authorized`), and no human approval can convert the factor to R1/R2; the work must be redesigned to remove the R3 factor before a contract can be authorized.
- **Postconditions:** Every implemented Task has a traceable, pre-authorized contract; no Task with an unresolved R3 factor is ever authorized, regardless of human input.
- **Risk tier impact:** R0/R1 by default. R2 only when a `risk_factors` entry matches an `r2_boolean_triggers`/`r2_value_triggers` entry in `governance/risk_policy.json` and is resolved by a narrow human exception (a pre-registered trusted private task-branch push, `remote_operation = trusted_task_branch`, is R1, not R2, per `AUTONOMY_POLICY.md` §2.C). R3 — prohibited, not human-approvable — whenever an `r3_boolean_triggers` factor (e.g., `personal_tracking`) is true.
- **Related requirements:** FR-GOV-001, FR-GOV-002, FR-GOV-003

## UC-PAR-001 — Run non-overlapping parallel Tasks

- **Actor:** Claude (Fable orchestrator)
- **Goal:** Maximize safe parallelism across Tasks without writable-path or resource conflicts.
- **Trigger:** Multiple independent Tasks are ready to run in the same Wave.
- **Preconditions:** DAG dependencies for the candidate Tasks are satisfied.
- **Main flow:**
  1. Orchestrator validates that no two Tasks in a Wave share a `writable_paths` entry or `exclusive_resources` entry.
  2. Each Task runs in its own worktree/branch.
  3. Schema, migration, and shared-configuration changes are serialized into their own Wave.
- **Alternate/error flow:**
  - A conflict is detected → the conflicting Task is moved to a later Wave or the DAG is adjusted; this is not a human-approval event.
- **Postconditions:** No two concurrently-running Tasks can write the same file.
- **Risk tier impact:** R0/R1. A parallelism conflict is never escalated to a human.
- **Related requirements:** FR-GOV-004

## UC-REV-001 — Independently review a Task implementation

- **Actor:** Reviewer (different model/provider than the implementer)
- **Goal:** Produce a structured, read-only verdict before local integration.
- **Trigger:** A Task implementation and its tests are complete.
- **Preconditions:** Implementation branch and its recorded base commit are available for diff.
- **Main flow:**
  1. Reviewer compares the implementation branch to its base commit.
  2. Reviewer produces a `review-result` record with `verdict`, `summary`, `blocking_findings`, `non_blocking_findings`, and `tests_assessed`.
  3. `verdict = approved` or `approved_with_non_blocking_findings` allows integration; other verdicts do not.
- **Alternate/error flow:**
  - Reviewer shares the same model/provider profile as the implementer → review is invalid and must be reassigned.
  - `blocking_findings` is non-empty → integration is blocked until resolved.
- **Postconditions:** Every merged Task has an independent, non-self verdict on record.
- **Risk tier impact:** R0/R1.
- **Related requirements:** FR-REV-001, FR-REV-002

## UC-INT-001 — Integrate an approved Task locally

- **Actor:** Claude (Fable orchestrator / merge coordinator)
- **Goal:** Merge an approved Task into the integration branch through a single serialized queue.
- **Trigger:** A Task has an `approved` or `approved_with_non_blocking_findings` verdict.
- **Preconditions:** No blocking findings remain; Task changes are confined to its `writable_paths`.
- **Main flow:**
  1. Task is merged from the Integration Queue, one Task at a time.
  2. Deterministic verification (`scripts/verify.py` or equivalent) is re-run after each merge.
  3. Merge is local only; no remote push occurs as part of this use case.
- **Alternate/error flow:**
  - Verification fails after merge → merge is rolled back or the next Task is blocked until resolved; this is not a human-approval event unless it triggers an R2 condition.
  - A worker attempts to merge directly from its own worktree → rejected; only the orchestrator merges through the queue.
- **Postconditions:** Integration branch history reflects one verified Task at a time.
- **Risk tier impact:** R0/R1 for local merge, and R1 (not R2) for a push that satisfies every pre-registered trusted private task-branch condition in `AUTONOMY_POLICY.md` §2.C (`remote_operation = trusted_task_branch`: fingerprint-matched private remote, allowed task-branch pattern, fast-forward only). A push that does not meet all of those conditions, or that targets a protected/default branch, tag, release, or deployment, remains R2; a push that also matches an `r3_boolean_triggers` condition is R3/prohibited.
- **Related requirements:** FR-INT-001, FR-INT-002
