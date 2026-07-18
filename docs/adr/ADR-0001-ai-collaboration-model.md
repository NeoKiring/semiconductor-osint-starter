# ADR-0001: Risk-Based Claude–Codex Collaboration

- Status: Accepted by project policy
- Date: 2026-07-16
- Decision authority: `AUTONOMY_POLICY.md`

## Context

Two AI coding agents work against one local repository. v1.0.0 required human approval before every Task Contract and local merge. This duplicated independent review and created unnecessary latency.

## Decision

- Claude owns requirements, architecture, risk classification, R0/R1 task authorization, orchestration, and independent review.
- Codex owns scoped implementation and tests.
- R0/R1 tasks require no human approval.
- Codex may create local task commits.
- Claude may locally merge an approved task.
- Human intervention is limited to R2 exceptions, remote publication, production, destructive changes, security-boundary changes, and real investment decisions.
- R3 actions are prohibited.

## Consequences

Benefits:

- Higher development throughput
- Fewer idle approval waits
- Clear exceptional human boundary
- Independent review remains intact
- Local work remains reversible

Risks:

- AI may misclassify an R2 task as R1.
- Local commit history may become noisy.
- Strong policy validation and milestone summaries are required.

## Controls

- Machine-readable risk policy
- Task policy validation
- Claude independent verdict
- Network-disabled Codex sandbox
- Deny rules for push, destructive Git, and downloads
- R2 exception records
