# Model Routing Policy
## Fable 5 Orchestrator with Heterogeneous Workers

## 1. Orchestrator — Claude Fable 5

Responsibilities:

- Goal interpretation
- Architecture and milestone ownership
- Task decomposition
- DAG construction
- Risk classification
- Path/resource conflict analysis
- Model routing
- Concurrency budget
- Failure recovery
- Integration ordering
- Final milestone summary

Prohibited by default:

- Routine production-code implementation
- Reviewing code it implemented itself
- Running multiple writers in the same worktree
- Bypassing deterministic scheduler decisions

## 2. Complex code implementer — Codex / GPT-5.6 Sol

Use for:

- Cross-module changes
- Persistence and migration code
- Security-sensitive code
- Concurrency and orchestration engine
- Hard debugging
- Complex parser architecture
- Integration-conflict remediation

Default effort: high/xhigh where available.  
Default maximum concurrency: 1.

## 3. Balanced code implementer — Codex / GPT-5.6 Terra

Use for:

- Unit and integration tests
- Isolated adapters
- Parser implementation
- CRUD and deterministic transformations
- CLI commands
- Refactoring with stable interfaces
- Routine bug fixes

Default maximum concurrency: 2.

## 4. Domain and documentation implementer — Claude Sonnet 5

Use for:

- Semiconductor ontology
- Domain Pack content
- Requirements and ADR drafts
- Source qualification notes
- Prompt and Eval cases
- Report templates
- Documentation-heavy implementation

Sonnet may edit only its own worktree and Task scope.

## 5. Independent review

### OpenAI implementation

Reviewer: Claude Sonnet 5.

Review dimensions:

- Contract compliance
- Architecture
- Security
- Error handling
- Test adequacy
- PIT correctness
- Auditability
- Domain semantics

### Sonnet implementation

Reviewer: Codex / GPT-5.6 Sol in read-only sandbox.

### High-impact R1

Requires:

- Cross-provider model review
- Deterministic tests
- Fable integration-risk check

No extra human approval is required unless R2 is triggered.

## 6. Cheap/no-write profiles

Optional GPT-5.6 Luna or a fast Claude model may be used for:

- Log summarization
- Candidate Task classification
- Duplicate detection proposals
- Test failure clustering

These profiles have no write or approval authority.

## 7. No silent fallback

Every execution record stores:

- requested provider/model
- resolved provider/model when observable
- CLI version
- start/end time
- cost/usage when observable
- fallback indicator

If a model is unavailable, the Task becomes `agent_unavailable`. Fable may select an explicit alternative profile and record the reroute. Silent fallback is prohibited.
