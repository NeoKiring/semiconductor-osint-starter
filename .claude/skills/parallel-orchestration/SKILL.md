---
name: parallel-orchestration
description: Validate a Task DAG, compute conflict-free waves, route heterogeneous models, run isolated worktrees, and serialize integration.
argument-hint: orchestration/plans/PLAN-XXXX.json
disable-model-invocation: true
allowed-tools:
  - Read
  - Glob
  - Grep
  - Bash
---

For the Plan at `$ARGUMENTS`:

1. Run policy, orchestration, and plan validation.
2. Ask `sonnet-plan-reviewer` to critique the plan in parallel with deterministic validation.
3. Resolve deterministic failures by editing the Plan/Task Contracts, not by bypassing checks.
4. Display Waves and model routes.
5. Run `python scripts/parallel_orchestrator.py run --plan $ARGUMENTS`.
6. Monitor status and recover failed lanes.
7. Report integrated tasks, failures, costs when observable, and only genuine R2 decisions.
