# Parallel Execution Policy
## v1.2.0

## 1. Objective

並列化によって速度を上げつつ、ファイル競合、Schema不整合、migration順序崩壊、レビュー自己承認、merge競合を防ぐ。

## 2. Invariants

```text
1 Task = 1 Contract = 1 Branch = 1 Worktree = 1 Implementer
       = 1 Independent Reviewer = 1 Verdict = 1 Integration Result
```

- Fable 5はOrchestratorであり、通常の実装Laneには入らない。
- 実装者とReviewerは異なるprovider/model familyにする。
- 同じworktreeを複数Agentで共有しない。
- 同じTaskを複数Agentが同時実装しない。
- mergeはIntegration Worktreeで一件ずつ行う。
- 同じWaveのTaskは同じIntegration Commitからbranchする。
- Raw Vaultはworktreeへ複製しない。

## 3. Parallelizable Task

以下をすべて満たすTaskだけ並列実行できる。

- DAG上で未完了dependencyがない
- `writable_paths`が他Taskと重ならない
- `exclusive_resources`が他Taskと重ならない
- serial resourceに該当しない
- R0/R1としてpolicy checkを通過
- integration branchの同一commitをbaseとする

## 4. Serial resources

以下は原則として1つのTaskだけが占有する。

- `schema-registry`
- `database-migration`
- `dependency-manifest`
- `project-settings`
- `autonomy-policy`
- `source-registry-state`
- `integration-branch`
- `release-metadata`

固定パス:

- `pyproject.toml`
- `requirements*.txt`
- `schemas/**`
- `migrations/**`
- `.claude/**`
- `.codex/**`
- `governance/**`
- `contracts/templates/**`

これらを変更するTaskは、他の実装Taskと同じWaveへ入れない。

## 5. Concurrency defaults

| Lane | Default maximum |
|---|---:|
| All implementation agents | 3 |
| GPT-5.6 Sol implementer | 1 |
| GPT-5.6 Terra implementer | 2 |
| Sonnet 5 implementer | 2 |
| Review agents | 2 |
| Merge / integration | 1 |

## 6. States

```text
planned
→ ready
→ worktree_created
→ implementing
→ implementation_complete
→ deterministic_checks
→ review_pending
→ reviewing
→ changes_requested ─┐
                     └→ implementing
→ approved
→ integration_queued
→ integrating
→ integrated
→ full_verify
→ closed
```

Failure states:

- `blocked_dependency`
- `blocked_policy`
- `implementation_failed`
- `review_failed`
- `scope_violation`
- `integration_conflict`
- `verification_failed`
- `agent_unavailable`

## 7. Merge policy

- Merge queue is FIFO by default, then priority, then task ID.
- `--no-ff` merge only.
- Merge conflict causes automatic abort and `integration_conflict`.
- Fable decides whether to rebase/rework or change DAG.
- Full verify runs after each merge.
- Failed full verify rolls back the merge in the Integration Worktree only.

## 8. Cleanup

Task worktree removal requires:

- implementation commit exists
- independent verdict is approved
- task branch integrated
- post-merge verify passed
- logs and state persisted

Stale or failed worktrees remain until `recover` or explicit cleanup.
