# AUTONOMY POLICY
## Minimum-Human-Intervention Policy

Version: 1.1.1  
Status: Active  
Effective date: 2026-07-16  
Precedence: This file overrides any older workflow wording.

---

## 1. Principle

Human approval is an exception boundary, not a normal development state.

Normal local development uses:

```text
deterministic policy check
→ Claude task authorization
→ Codex implementation and tests
→ Claude independent review
→ local integration
→ next task
```

R0 and R1 require zero human approvals.

The system must also reject **unnecessary R2 classification**. Agents may not classify ordinary work as R2 merely to transfer responsibility to the human.

---

## 2. Unavoidable or justified human boundaries

### A. One-time workspace trust

Claude Code applies project allow rules only after the user accepts workspace trust. This is a tooling trust decision, not a per-task approval.

### B. Narrow R2 exception

Human action is required only for the exact risky operation when one or more machine-readable R2 triggers are present:

- Public status, license, terms, storage rights, or automated-access rights are ambiguous
- Authentication, new credentials, or a new paid service is required
- Personal, sensitive, confidential, or potentially non-public data is involved
- A destructive or difficult-to-reverse migration, deletion, overwrite, or retention change is proposed
- The sandbox, deny rules, security boundary, secret handling, or network policy would be relaxed
- A material new external dependency has unresolved license or supply-chain risk
- A protected/default branch, public repository, release, deployment, or production environment would be changed
- The project mission, non-goals, or autonomy policy would materially change

Only the risky operation waits. Separable R0/R1 work continues.

### C. One-time trusted-remote registration

Remote push does not require approval on every push.

A human may register one trusted private remote once. After registration, AI may push ordinary task branches when all are true:

- Remote URL fingerprint matches the local trusted-remote record
- Repository exposure is recorded as private
- Branch name matches the allowed task-branch pattern
- Push is fast-forward only
- Default/protected branches, tags, releases, force pushes, and deletions are denied

Changing the trusted remote or its policy is R2.

### D. Actual investment decision

Buying, selling, position sizing, and portfolio allocation remain human decisions.

Generating, validating, or promoting a **supporting signal** is not an approval boundary. A signal may progress automatically through objective quality gates while remaining explicitly non-authoritative and non-executable.

---

## 3. Risk tiers

### R0 — Routine, local, reversible

Examples:

- Documentation
- Tests and fixtures
- Diagnostics
- Formatting, typing, lint
- Internal refactoring preserving interfaces
- Parser fixes for already qualified sources

Human approval: 0.

### R1 — Bounded engineering or research

Examples:

- New functionality inside approved architecture
- Additive/reversible schema migration
- New parser or official API covered by qualification policy
- Supporting-signal lifecycle changes that satisfy predefined quality gates
- New allowlisted dependency
- Push to a pre-registered trusted private task branch

Human approval: 0.

### R2 — Narrow human exception

A deterministic trigger requires one decision for the specific action.

Human approval: 1 for that action only.

### R3 — Prohibited

Examples:

- Authentication or CAPTCHA bypass
- Terms circumvention
- Impersonation or social engineering
- Private-account access
- Personal tracking
- Stolen or leaked confidential data
- Provenance concealment
- Autonomous trading

Human approval cannot authorize R3.

---

## 4. Evidence and report review

Human verification is not required for every Evidence item.

Verification states:

- `unreviewed`
- `machine_validated`
- `cross_checked`
- `human_verified`
- `rejected`
- `superseded`

Routine reports may use `cross_checked` Evidence when confidence and provenance are visible.

`human_verified` is optional during data operations. It is appropriate when the owner relies on a high-impact number for an actual investment decision, but it does not block collection, parsing, signal research, or report generation.

---

## 5. Signal lifecycle

```text
idea
→ candidate
→ research_only
→ shadow_validated
→ approved_supporting_signal
→ degraded
→ retired
```

Promotion through `approved_supporting_signal` is automatic when predefined statistical, Point-in-Time, data-quality, and economic-rationale gates pass.

No signal is a trade instruction. Actual investment use remains human.

---

## 6. Integration

For R0/R1:

- Claude authorizes.
- Codex implements.
- Claude independently reviews.
- Approved work may be committed and integrated locally.
- If trusted-remote policy is configured, the task branch may be pushed without a new approval.
- No generic “continue?” prompt is permitted.

For R2:

- Create one exception record.
- Ask one narrow question.
- Continue safe work.
