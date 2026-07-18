# Definition of Done

A local R0/R1 task is Done when:

- A unique Task Contract exists.
- The task has a valid R0/R1 risk classification.
- Claude has authorized the task under `AUTONOMY_POLICY.md`.
- Changes remain within writable paths.
- Acceptance criteria pass.
- Required tests pass.
- Security and Point-in-Time invariants pass.
- Documentation is updated when behavior changes.
- Codex creates a status record.
- Claude creates an independent approved verdict.
- Blocking findings are zero.
- The change is committed locally and may be merged locally.
- Rollback is documented.
- No secret or personal data is introduced.

Human review is not part of the normal R0/R1 Definition of Done.

Human action is required only when:

- The task is R2.
- The action is remote push, release, deployment, production promotion, or destructive migration.
- The result is used for an actual investment decision.
