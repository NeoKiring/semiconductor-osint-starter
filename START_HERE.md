# START HERE
## v1.2.0 Parallel Worktree Edition

## 1. 必須前提

- Git
- Python 3.11+
- Claude Code v2.1.210以降を推奨
- Fable 5を利用できるClaudeアカウント
- Sonnet 5を利用できるClaudeアカウント
- Codex CLI
- GPT-5.6 Sol/Terraを利用できるCodex環境

Claude Codeは、Fable 5、Sonnet 5、worktree、background subagent、出力スキャン等の機能がCLIバージョンに依存します。`claude update`後に`claude --version`を確認してください。

## 2. 初期診断

```bash
python scripts/doctor.py
python scripts/policy_check.py
python scripts/orchestration_check.py
python scripts/verify.py
```

## 3. Git初期化

まだGitリポジトリでない場合:

```bash
git init
git add .
git commit -m "Initialize semiconductor OSINT starter v1.2.0"
```

並列worktreeは基準commitが存在しないと作成できません。

## 4. Claude Code起動

```bash
claude --model fable
```

初回workspace trustは一度だけ受け入れます。

## 5. 並列計画の確認

```bash
python scripts/parallel_orchestrator.py validate \
  --plan orchestration/plans/PLAN-0001-bootstrap.json

python scripts/parallel_orchestrator.py waves \
  --plan orchestration/plans/PLAN-0001-bootstrap.json
```

`run --dry-run`はworktreeやAgentを起動せず実行計画を表示します。

```bash
python scripts/parallel_orchestrator.py run \
  --plan orchestration/plans/PLAN-0001-bootstrap.json \
  --dry-run
```

## 6. 実行

Fable 5 Orchestratorに`docs/handoff/FIRST_SESSION_PROMPTS.md`のプロンプトを渡します。Fableは一度に最大3 implementation laneを起動し、レビューは最大2、mergeは常に1に制限します。

## 7. 障害時

```bash
python scripts/parallel_orchestrator.py status --plan <PLAN>
python scripts/parallel_orchestrator.py recover --plan <PLAN>
python scripts/parallel_orchestrator.py cleanup --plan <PLAN>
```

worktreeはreview・integration・verify完了前に削除しません。
