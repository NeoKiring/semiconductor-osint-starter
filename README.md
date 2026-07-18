# Semiconductor OSINT Investment Intelligence
## v1.2.0 Parallel Worktree Edition

半導体、半導体製造装置、電子部品向けOSINT投資インテリジェンス基盤の、複数AI Agent並列開発スターターです。

## 開発体制

```text
Claude Fable 5
  └─ Orchestrator / Program Manager / DAG Owner / Merge Coordinator
       ├─ Codex + GPT-5.6 Sol   : 複雑なコード実装
       ├─ Codex + GPT-5.6 Terra : 定型・中規模実装、テスト、Parser
       ├─ Claude Sonnet 5       : Domain/文書実装、OpenAI実装の独立レビュー
       └─ GPT-5.6 Sol Reviewer  : Sonnet実装の独立レビュー
```

Fable 5自身は通常、production codeを書きません。Task分解、依存関係、モデル選択、並列Wave、競合解消、統合順序を管理します。

## 並列化の安全条件

- Taskごとに独立Git worktree
- Taskごとに独立branch
- DAG上で依存関係なし
- `writable_paths`が非競合
- `exclusive_resources`が非競合
- Schema、migration、共有設定、integrationは原則直列
- 実装者とReviewerは異なるモデル系統
- mergeは1本のIntegration Queueで直列化
- mergeごとに決定論的verifyを再実行

## 初回確認

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\bootstrap.ps1
.\scripts\verify.ps1
python scripts/parallel_orchestrator.py validate --plan orchestration/plans/PLAN-0001-bootstrap.json
python scripts/parallel_orchestrator.py waves --plan orchestration/plans/PLAN-0001-bootstrap.json
claude --model fable
```

WSL/Linux:

```bash
bash scripts/bootstrap.sh
bash scripts/verify.sh
python scripts/parallel_orchestrator.py validate --plan orchestration/plans/PLAN-0001-bootstrap.json
python scripts/parallel_orchestrator.py waves --plan orchestration/plans/PLAN-0001-bootstrap.json
claude --model fable
```

最初のClaude Code指示は`docs/handoff/FIRST_SESSION_PROMPTS.md`にあります。

## 重要

本システムは自動売買システムではありません。生成されたSignalは補助情報であり、実際の売買判断は人間が行います。
