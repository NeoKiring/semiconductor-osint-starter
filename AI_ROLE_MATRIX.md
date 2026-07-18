# AI Role Matrix — v1.2.0

| Step | Primary | Secondary / Review | Write authority |
|---|---|---|---|
| Program orchestration | Claude Fable 5 | Sonnet plan reviewer | Plans/contracts/state only |
| Architecture | Claude Fable 5 | Sonnet 5 architecture critic | Docs/contracts |
| DAG and conflict validation | Deterministic Python | Fable interprets | State only |
| Complex implementation | Codex + GPT-5.6 Sol | Sonnet 5 reviewer | Task worktree only |
| Routine implementation/tests | Codex + GPT-5.6 Terra | Sonnet 5 reviewer | Task worktree only |
| Domain Pack/docs implementation | Sonnet 5 | GPT-5.6 Sol reviewer | Task worktree only |
| Security review | Sonnet 5 + deterministic checks | Fable triage | Verdict only |
| Integration | Serialized Python merge queue | Fable coordinator | Integration worktree |
| Full verification | Deterministic scripts | Sonnet integration reviewer | No production edits |
| Human | R2 and investment decisions | — | External/irreversible boundary |

## Separation rules

- Implementer never writes its own verdict.
- Reviewer never edits implementation files.
- Fable does not override a deterministic path/resource conflict without changing the plan and recording the reason.
- Merge worker does not generate implementation changes.
