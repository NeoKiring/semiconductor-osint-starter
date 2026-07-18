# Claude・Codex・Human Handoff Protocol
## v1.1.0

## Normal R0/R1 flow

```text
Claude creates and authorizes task
→ Codex implements and tests
→ Codex records status and local commit
→ Claude performs independent review
→ Codex fixes blocking findings
→ Claude approves verdict
→ Claude integrates locally
→ Workflow continues
```

No human approval is required in this normal flow.

## R2 exception flow

```text
Agent identifies exact R2 action
→ Safe separable work continues
→ Agent creates exception request
→ Human decides only the risky action
→ Approved conditions are recorded
→ Work resumes
```

## R3 flow

The action is denied and must not be reframed to evade the prohibition.

## State model

```text
draft
→ ai_authorized
→ in_progress
→ review_requested
→ changes_required (loop)
→ approved
→ locally_integrated
```

R2 adds:

```text
human_exception_pending
→ human_exception_approved | denied
```

## Git

R0/R1:

- Local branches, commits, and merges are allowed.
- Codex may commit its scoped implementation.
- Claude may merge after independent approval.
- Existing user changes must be isolated.

R2:

- Remote push, protected branch, release, and deployment require a human decision.
