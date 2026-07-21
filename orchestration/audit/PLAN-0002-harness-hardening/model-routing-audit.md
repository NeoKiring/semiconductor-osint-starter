# PLAN-0002 Model Routing Audit

## TASK-0212 Orchestrator Fallback

| Item | Recorded value |
|---|---|
| Plan | PLAN-0002-harness-hardening |
| Task | TASK-0212-plan-summary-audit-reconciliation |
| Requested orchestrator | Fable 5 |
| Actual orchestrator | Claude Sonnet 5 |
| Fallback reason | Fable 5 usage credits unavailable |
| Silent fallback | No |
| Owner approval before fallback | No |
| Implementation model | GPT-5.6 Sol |
| Implementation commit | `0de8bbbf0420baf4f14edf0f3a92b942ad2306e9` |
| Independent reviewer | Claude Sonnet 5 |
| Review verdict | approved |
| Review gates | scope_ok=true, security_ok=true, pit_ok=true |
| Integration merge | `483fdc51bfa6f5effc3740a20c528a58fb35b91d` |
| Full verification | 113 tests passed |
| Rollback decision | Not required |
| Owner disposition | Accepted after read-only audit |

## Assessment

Claude Code automatically changed the session orchestrator from Fable 5 to Claude Sonnet 5 because Fable 5 usage credits were unavailable.

The change was displayed to the owner and therefore was not a silent fallback. The owner did not approve the rerouting before execution began.

The resulting implementation is accepted because:

1. Implementation remained assigned to the approved `codex-sol-implementer` profile using GPT-5.6 Sol.
2. The implementation commit was preserved separately.
3. An independent reviewer process produced a complete review result.
4. The review verdict was `approved`.
5. `scope_ok`, `security_ok`, and `pit_ok` were all true.
6. Full verification completed successfully with 113 tests.
7. No automatic merge to main, remote push, release, or deployment occurred.
8. PLAN-0001 state and logs were not modified.

## Governance Follow-up

Future orchestration policy should explicitly define:

- whether orchestrator fallback is permitted;
- which fallback models are allowed;
- whether owner approval is required before fallback;
- how fallback events are recorded;
- whether execution must pause when the requested orchestrator is unavailable.

The machine-readable source of this record is:

`orchestration/audit/PLAN-0002-harness-hardening/model-routing-events.jsonl`
