# Parallel Recovery Runbook

## agent_unavailable

- Confirm CLI availability and model access.
- Record requested and alternative profile.
- Fable may explicitly reroute; do not silently fallback.

## implementation_failed

- Inspect `.orchestrator/logs/<plan>/<task>/`.
- If transient, rerun within `max_attempts`.
- If contract ambiguity, revise Task Contract and revalidate DAG.

## scope_violation

- Do not commit or merge.
- Preserve worktree for diagnosis.
- Return Task to implementer with exact out-of-scope paths.

## changes_requested

- Resume the same Task worktree.
- Provide structured reviewer findings.
- Re-run deterministic tests and independent review.

## integration_conflict

- Merge is automatically aborted.
- Fable decides whether to:
  - serialize the conflicting tasks,
  - rebase/rework the later task,
  - extract a shared prerequisite Task.

## verification_failed after merge

- Do not merge further Tasks.
- Preserve Integration Worktree and logs.
- Create a remediation Task based on the failed integration commit.

## stale worktree

```bash
python scripts/parallel_orchestrator.py status --plan <PLAN>
git worktree list
python scripts/parallel_orchestrator.py cleanup --plan <PLAN>
```

Use `--force` only after preserving changes and logs.
