# ADR-0002: Minimum Human Intervention

- Status: Accepted
- Date: 2026-07-16

## Decision

- Remove human approval from supporting-signal promotion.
- Remove human verification as a universal Evidence prerequisite.
- Permit cross-checked Evidence for routine research outputs.
- Replace per-push approval with one-time trusted private remote registration.
- Reject both under-classified risk and unnecessary R2 classification.
- Restrict raw Codex and Git mutation commands; use policy-aware wrappers.

## Rationale

A safe system does not need frequent human confirmation when deterministic controls can enforce the same boundary more reliably. Human attention is reserved for ambiguity, irreversible effects, external/public changes, sensitive data, and investment decisions.
