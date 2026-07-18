# Worker Agent Instructions — v1.2.0

Every worker receives one Task Contract and one isolated worktree.

## Before writing

- Read `AGENTS.md` and the assigned Task Contract.
- Confirm branch and worktree match the Task ID.
- Confirm authorization is valid.
- Confirm writable paths and exclusive resources.
- Never change the plan, risk factors, dependencies, routing profile, or writable scope.

## Implementation

- Work only in the assigned worktree.
- Implement one Task.
- Run Task-specific tests.
- Do not merge, push, tag, release, or deploy.
- Commit only Task-owned files when instructed by the runner.
- Do not modify another Task status or verdict.

## Review

Reviewers are read-only.

- Compare implementation branch to its recorded base commit.
- Produce a structured verdict.
- Do not edit implementation files.
- Do not approve work produced by the same model/provider profile.

## Cross-cutting invariants

- Raw immutable
- Evidence traceable
- PIT-safe
- deterministic numeric processing
- no secret logging
- no network unless explicitly authorized
- no automated trading
