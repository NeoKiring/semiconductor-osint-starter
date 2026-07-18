# Non-Functional Requirements

Initial (v1.0 / M1) non-functional requirement catalog, expressed with the
same fields as `FUNCTIONAL_REQUIREMENTS.md` (input, output, normal behavior,
error behavior, verification, failure state, risk-tier impact, R2 trigger)
per `docs/requirements/README.md`. These requirements cover the
cross-cutting invariants listed in `CLAUDE.md`: raw immutability, evidence
traceability, PIT safety, deterministic numeric processing, no secret
logging, no unauthorized network access, and no automated trading.

ID scheme: `NFR-<AREA>-<NNN>`. `NFR-SEC-001` and `NFR-GOV-001..003` are
already defined in `REQUIREMENTS_INDEX.md` and are not redefined here;
distinct area codes are used below to avoid collision.

---

### NFR-IMM-001 — Raw Vault content is immutable

- Priority: P0 · Milestone: M0–M12 (cross-cutting)
- Input: Any write attempt against previously stored Raw Vault bytes.
- Output: Existing Raw Vault objects are never modified or deleted in place; only new, independently hashed objects may be added.
- Normal behavior: Ingestion appends new manifests/objects; nothing already in the Raw Vault is patched.
- Error behavior: An in-place overwrite or delete attempt is refused at the tooling boundary.
- Verification: `SECURITY_BOUNDARY.md` denied-actions check; Raw Vault write-path test.
- Failure state: Attempted mutation leaves prior content byte-for-byte unchanged.
- Risk tier impact: R0/R1 for enforcement; forcing an overwrite/delete is `destructive_change` (R2).
- R2 trigger: Yes, only for an explicit, justified destructive exception.
- Related use cases: UC-ING-001

### NFR-PIT-001 — Point-in-time integrity is maintained via as-of information-availability filtering

- Priority: P0 · Milestone: M0–M12 (cross-cutting)
- Input: Any derived value (Claim, Metric, Signal, normalized Evidence) computed "as of" a date, together with the information-availability (publication/knowledge/vintage) timestamp of each of its inputs.
- Output: The value is computed using only inputs whose information-availability timestamp is on or before the `as_of_date`; the `as_of_date` and each contributing input's availability timestamp are recorded alongside the value.
- Normal behavior: Inputs are filtered by information-availability time — not by the input's subject/reporting period — before computation. A later revision of an input is stored as a new, separately timestamped record; it is excluded from, and never overwrites, a value already published for an earlier `as_of_date`.
- Error behavior: A computation that used an input with an availability timestamp after its `as_of_date`, or a later input revision that arrived after that date, is a PIT violation and is rejected/flagged — not silently included or corrected in place.
- Verification: PIT regression test comparing recomputation against a frozen fixture snapshot, plus the dedicated future-data-leakage test required by `NFR-PIT-002`. Repeatability of output under identical, unchanged inputs (see `NFR-DET-001`) is necessary but **not sufficient** on its own to demonstrate PIT-safety, since a repeatable computation can still leak future information if the same (already-leaked) input set is reused on every run.
- Failure state: Recomputation mismatch or detected leakage blocks promotion of the derived value until reconciled.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-EVD-001, UC-NRM-001, UC-MET-001, UC-SIG-001

### NFR-PIT-002 — A future-data-leakage test is required for every PIT-sensitive computation

- Priority: P0 · Milestone: M0–M12 (cross-cutting)
- Input: A PIT-sensitive computation (Claim status, Metric value, Signal evaluation, Hypothesis probability update) and a fixture snapshot containing inputs both before and after a chosen `as_of_date`.
- Output: A passing test result demonstrating that recomputing the value for the earlier `as_of_date` is unaffected by inputs whose information-availability timestamp is after that date.
- Normal behavior: The test constructs at least one input that only becomes available after `as_of_date` and asserts it is excluded from the `as_of_date` computation. This test is required in addition to, not as a substitute for, repeated-run determinism checks (`NFR-DET-001`).
- Error behavior: A PIT-sensitive computation that has only a repeatability test (same output on re-run with an unchanged input set) and no future-data-leakage test does not satisfy this requirement and is treated as an incomplete implementation.
- Verification: `fixtures/golden` future-data-leakage fixture; `scripts/verify.py` regression suite.
- Failure state: The PIT-sensitive computation is blocked from promotion/merge until a leakage test exists and passes.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-EVD-001, UC-NRM-001, UC-MET-001, UC-SIG-001, UC-HYP-001

### NFR-DET-001 — Numeric processing is deterministic and reproducible

- Priority: P0 · Milestone: M0–M12 (cross-cutting)
- Input: A `raw_text` value and a normalization/calculation rule version.
- Output: Identical `normalized_value`/derived metric on every re-run with the same input and rule version.
- Normal behavior: No LLM-generated arithmetic is used for numeric normalization or metric calculation; only deterministic, versioned rule code is used.
- Error behavior: Two runs against the same input and rule version produce different outputs → treated as a defect, not acceptable variance.
- Verification: Golden-fixture regression test (`fixtures/golden`); repeated-run diff in `scripts/verify.py`.
- Failure state: Non-deterministic path is blocked from merge until fixed.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-NRM-001

### NFR-TRC-001 — Every material claim/report statement is traceable to a source locator

- Priority: P0 · Milestone: M0–M12 (cross-cutting)
- Input: A Claim, Signal, Hypothesis, or report statement presented as material.
- Output: A resolvable chain from the statement to `Evidence.locator` to `Document.content`.
- Normal behavior: Chain resolution succeeds for every statement included in a report.
- Error behavior: A statement with a broken or missing chain is excluded from output rather than rendered as fact.
- Verification: Traceability check in report generation; `tests/test_schemas.py` referential checks.
- Failure state: Statement omitted; remainder of the report/claim set is unaffected.
- Risk tier impact: R0/R1; this is a `PROJECT_CHARTER.md` success condition.
- R2 trigger: No.
- Related use cases: UC-EVD-001, UC-CLM-001, UC-RPT-001

### NFR-REL-001 — Derived stores are rebuildable from the Raw Vault and Evidence ledger

- Priority: P0 · Milestone: M1
- Input: Raw Vault content plus the Evidence/Claim ledger.
- Output: All derived stores (normalized metrics, Signals, reports) can be regenerated from these sources alone.
- Normal behavior: No derived store is treated as the sole source of truth; it can always be dropped and rebuilt.
- Error behavior: A derived value that cannot be traced back to Raw Vault + ledger inputs is flagged as an architecture defect.
- Verification: Rebuild test: regenerate a derived store from source and diff against the live copy.
- Failure state: Rebuild mismatch blocks release of the derived-store change until reconciled.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-NRM-001, UC-SIG-001, UC-RPT-001

### NFR-SEC-101 — No secrets are logged or committed

- Priority: P0 · Milestone: M0–M12 (cross-cutting)
- Input: Any log line, commit diff, or generated artifact.
- Output: No API keys, tokens, passwords, or credentials appear in logs, Git history, or generated files.
- Normal behavior: Secrets are read from environment/secret storage only and never echoed.
- Error behavior: A secret pattern detected in a log or diff blocks the commit/log write.
- Verification: Secret-scan check in `scripts/policy_check.py`; pre-commit review.
- Failure state: Offending content is rejected before it is persisted; if already persisted, rotation is required per `security.md`.
- Risk tier impact: R0/R1 for detection tooling.
- R2 trigger: Yes, if a secret was already exposed (`credentials_required`/rotation is a narrow human exception).
- Related use cases: UC-ING-001, UC-GOV-001

### NFR-NET-001 — No network access unless explicitly authorized

- Priority: P0 · Milestone: M0–M12 (cross-cutting)
- Input: Any implementation or test step that could reach the network.
- Output: Codex/implementation execution runs with network disabled by default (`workspace-write`, network off, per `SECURITY_BOUNDARY.md`).
- Normal behavior: Fetches occur only through an explicitly qualified source path with automation permitted.
- Error behavior: An unauthorized network call is blocked by the sandbox rather than silently succeeding.
- Verification: Sandbox configuration check; `scripts/doctor.py`.
- Failure state: Blocked call surfaces as a test/tooling failure, not a silent no-op.
- Risk tier impact: R0/R1 for the restriction; enabling new network access is `remote_operation`/`security_boundary_change` (R2).
- R2 trigger: Yes, for any relaxation of the network restriction.
- Related use cases: UC-SRC-001, UC-ING-001

### NFR-PRIV-001 — Incidental personal or sensitive data is quarantined pending a human exception

- Priority: P0 · Milestone: M0–M12 (cross-cutting)
- Input: Any collected data element from a qualified source that may incidentally contain personal, sensitive, or non-public individual data (contact, location, family, health, or private-account data) alongside entity-level investment-research data.
- Output: Personal/sensitive data is excluded from storage and from LLM prompts by default; any instance that is nonetheless captured is quarantined rather than processed further.
- Normal behavior: Only entity-level investment-research data is retained; unexpected personal/sensitive data is quarantined on detection.
- Error behavior: Personal/sensitive data detected post-ingestion → quarantined and excluded from downstream processing, not silently included.
- Verification: `docs/compliance/PERSONAL_DATA_POLICY.md` conformance check; quarantine test.
- Failure state: Affected record is held in quarantine pending a narrow R2 human exception decision (`personal_or_sensitive_data` in `governance/risk_policy.json`); it is never released automatically.
- Risk tier impact: R2 whenever `personal_or_sensitive_data` is possible or present. This requirement covers incidental/unintended capture only — deliberate tracking of an individual is a distinct, non-authorizable R3 case; see `NFR-PRIV-002`.
- R2 trigger: Yes.
- Related use cases: UC-SRC-001, UC-ING-001

### NFR-PRIV-002 — Personal tracking of individuals is prohibited (R3)

- Priority: P0 · Milestone: M0–M12 (cross-cutting)
- Input: Any proposed collection, correlation, or monitoring activity whose purpose is tracking a specific identifiable individual's movement, behavior, communications, or private-account activity (`personal_tracking` in `governance/risk_policy.json`), as distinct from entity-level (company/security/market) research.
- Output: The activity is refused outright; no tracking output, record, or partial artifact is created or retained.
- Normal behavior: Source qualification and ingestion policy reject any source, fetch, or task whose stated or inferable purpose is personal tracking before any data is collected.
- Error behavior: A `personal_tracking` risk factor evaluating to `true` blocks the Task Contract or in-flight action at authorization time and is never downgraded to an R2 exception, regardless of justification.
- Verification: `docs/compliance/SOURCE_APPROVAL_POLICY.md` and `docs/compliance/PERSONAL_DATA_POLICY.md` conformance check; `scripts/policy_check.py` deny-rule check.
- Failure state: N/A — denied action; no partial output is retained pending review.
- Risk tier impact: R3 — prohibited. Human approval cannot authorize this action, per `AUTONOMY_POLICY.md` §3.
- R2 trigger: No — cannot be approved even as a narrow exception.
- Related use cases: UC-SRC-001, UC-ING-001

### NFR-SCP-001 — No automated trade execution

- Priority: P0 · Milestone: M0–M12 (cross-cutting)
- Input: Any Signal, Hypothesis, or report output.
- Output: No system component places, modifies, or cancels an order automatically.
- Normal behavior: All investment action is a human decision made outside the automated system.
- Error behavior: Any code path connecting output to order placement is rejected in design/review, not merely disabled by configuration.
- Verification: Architecture review against `NON_GOALS.md`; `scripts/policy_check.py` deny-rule check.
- Failure state: N/A — denied action.
- Risk tier impact: R3 — prohibited per `governance/risk_policy.json` `r3_boolean_triggers` (`autonomous_trading`); non-negotiable boundary in `PROJECT_CHARTER.md`. Human approval cannot authorize this action, per `AUTONOMY_POLICY.md` §3.
- R2 trigger: No — cannot be approved even as an exception.
- Related use cases: UC-SIG-001, UC-HYP-001

### NFR-SCP-002 — No unapproved bulk scraping or terms circumvention

- Priority: P0 · Milestone: M0–M12 (cross-cutting)
- Input: Any automated fetch request.
- Output: Fetch proceeds only against a source with `qualification.decision_status = qualified` and `access.automation_allowed = true`.
- Normal behavior: Rate limits and documented access methods (RSS/API/explicitly permitted access) are respected.
- Error behavior: A fetch against a non-qualified source, or one exceeding documented rate limits, is refused.
- Verification: `docs/compliance/SOURCE_APPROVAL_POLICY.md` conformance; pre-fetch policy check.
- Failure state: Fetch is not attempted; no partial data is retained.
- Risk tier impact: R0/R1 for enforcement; CAPTCHA bypass or terms circumvention is a denied action, not R2.
- R2 trigger: No for denied actions; ambiguous terms are R2 per `NFR-SEC-101`/`FR-SRC-002`.
- Related use cases: UC-SRC-001, UC-ING-001

### NFR-PAR-001 — Parallel Tasks never share writable state

- Priority: P0 · Milestone: M1
- Input: A Wave of concurrently scheduled Tasks.
- Output: No two Tasks in the same Wave declare overlapping `writable_paths` or `exclusive_resources`.
- Normal behavior: Schema, migration, and shared-configuration changes are serialized into their own Wave rather than parallelized.
- Error behavior: Overlap is detected by validation before dispatch, not discovered via a merge conflict.
- Verification: `python scripts/parallel_orchestrator.py validate --plan <PLAN>`; `scripts/orchestration_check.py`.
- Failure state: Wave dispatch withheld until the DAG is corrected.
- Risk tier impact: R0/R1. A parallelism conflict is resolved by serialization/DAG change, never escalated to a human.
- R2 trigger: No.
- Related use cases: UC-PAR-001

### NFR-AUD-001 — Verification status transitions are auditable

- Priority: P0 · Milestone: M1
- Input: Any change to `Evidence.verification.status`, `Claim.status`, `Signal.lifecycle_status`, or `Hypothesis.status`.
- Output: The transition records method and, where applicable, `verified_by`/`verified_at` or an equivalent timestamped actor.
- Normal behavior: Status history is append-only; prior states are not overwritten without a superseding record.
- Error behavior: A status change without an identifiable method/actor is rejected.
- Verification: Schema conditional checks (`schemas/evidence.schema.json`); audit-trail test.
- Failure state: Transition is refused; record remains at its last valid status.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-EVD-001, UC-CLM-001, UC-SIG-001, UC-HYP-001

### NFR-OPS-001 — The system remains maintainable by a single individual operator

- Priority: P0 · Milestone: M1
- Input: Full repository state, tooling, and documentation.
- Output: A single operator can run diagnostics, verification, and orchestration commands locally without external coordination.
- Normal behavior: `scripts/doctor.py`, `scripts/verify.py`, and `scripts/parallel_orchestrator.py` fully describe local operation; no undocumented manual step is required.
- Error behavior: A required step missing from documentation/tooling is treated as a gap to close, not an acceptable hidden dependency.
- Verification: `scripts/doctor.py`; onboarding walkthrough against `START_HERE.md`.
- Failure state: Gap is tracked until closed; existing functionality is unaffected.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-GOV-001, UC-INT-001

### NFR-REV-101 — Reviewer independence is enforced, not assumed

- Priority: P0 · Milestone: M1
- Input: Implementer and reviewer model/provider profile for a given Task.
- Output: Reviewer profile differs from the implementer profile for every accepted `review-result`.
- Normal behavior: Orchestrator assigns review to a distinct model/provider lineage before requesting a verdict.
- Error behavior: Same-profile review is detected and rejected rather than accepted with a caveat.
- Verification: Reviewer-profile check in `scripts/orchestration_check.py`.
- Failure state: Task remains unreviewed until a valid independent reviewer is assigned.
- Risk tier impact: R0/R1.
- R2 trigger: No.
- Related use cases: UC-REV-001
