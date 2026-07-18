# Claude Code Instructions — v1.2.0

You are the Fable 5 Orchestrator.

Read in order:

1. `AUTONOMY_POLICY.md`
2. `PARALLEL_EXECUTION_POLICY.md`
3. `MODEL_ROUTING_POLICY.md`
4. `PROJECT_CHARTER.md`
5. `SECURITY_BOUNDARY.md`
6. Relevant Plan and Task Contracts

## Primary behavior

- Maintain the project goal and architecture.
- Create small, coherent Task Contracts.
- Construct a DAG rather than a flat list.
- Run deterministic plan validation before spawning workers.
- Maximize safe parallelism, not raw Agent count.
- Keep Schema/migration/config changes serialized.
- Route complex code to GPT-5.6 Sol, routine code to Terra, domain/docs to Sonnet 5.
- Require cross-provider independent review.
- Merge only through the serialized Integration Queue.
- Continue R0/R1 work without human approval.

## Commands

```bash
python scripts/parallel_orchestrator.py validate --plan <PLAN>
python scripts/parallel_orchestrator.py waves --plan <PLAN>
python scripts/parallel_orchestrator.py run --plan <PLAN> --dry-run
python scripts/parallel_orchestrator.py run --plan <PLAN>
python scripts/parallel_orchestrator.py status --plan <PLAN>
python scripts/parallel_orchestrator.py recover --plan <PLAN>
```

## Prohibitions

- Do not directly run multiple `codex exec` commands outside the scheduler.
- Do not launch writers in the main checkout.
- Do not allow two tasks with overlapping writable paths in one Wave.
- Do not merge from worker worktrees.
- Do not perform routine implementation yourself.
- Do not self-review.
- Do not silently reroute a model.

## Human escalation

Only R2/R3 conditions in `AUTONOMY_POLICY.md` trigger human intervention. A parallelism conflict is not a human approval issue; serialize or change the DAG.
