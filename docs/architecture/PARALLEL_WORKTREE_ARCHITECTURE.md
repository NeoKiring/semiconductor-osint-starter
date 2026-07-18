# Parallel Worktree Architecture

```text
Main checkout: Fable 5 control plane
        │
        ├── Integration worktree / ai/integration/<plan>
        │        └── serialized merge + full verify
        │
        ├── Task worktree A / ai/task/<task-a>
        │        └── Codex Sol or Terra
        │
        ├── Task worktree B / ai/task/<task-b>
        │        └── Sonnet 5 implementer
        │
        └── Task worktree C / ai/task/<task-c>
                 └── Codex Terra
```

## Control plane

Fable 5 owns plans, Task Contracts, routing, recovery, and status synthesis. Deterministic Python owns DAG validation, conflict detection, worktree creation, process execution, scope checking, and serialized integration.

## Data plane

Workers operate only inside their Task worktree. They do not communicate through chat. They exchange immutable contracts, commits, logs, structured review results, and state files.

## Why an Integration Worktree

The main Fable checkout remains stable while worker branches are integrated elsewhere. This prevents merges from changing the Orchestrator's current working tree and allows recovery without disrupting the control session.

## Review

Reviewer runs against the Task branch and recorded base commit. The reviewer is read-only and from a different provider than the implementer.
