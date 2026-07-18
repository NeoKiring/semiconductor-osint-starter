# Project Charter

## Mission

公開・合法的に取得可能な半導体、半導体製造装置、電子部品情報を、原資料からEvidence、Claim、Metric、Signal、Hypothesisへ追跡可能に変換するローカル中心のOSINT調査・検証基盤を構築する。

## Operating model

- Claude Code: program management, architecture, risk classification, task authorization, independent review
- Codex CLI: scoped implementation and testing
- Human owner: exception decisions, external publication, production, and investment decisions

## Autonomy

`AUTONOMY_POLICY.md`を正本とする。

R0/R1のローカル開発はAIが自律進行する。人間の承認はTaskごとには要求しない。

## Success conditions

- Important report statements can be traced to source locators.
- Deterministic numeric transformations are reproducible.
- Point-in-Time integrity is maintained.
- Raw content is immutable.
- Derived stores are rebuildable.
- Routine development does not wait for repeated human approval.
- R2 exceptions are narrowly escalated.
- The project remains maintainable by an individual operator.

## Non-negotiable boundaries

- No automated trading
- No access-control bypass
- No impersonation or private-account access
- No personal tracking
- No unverified AI output promoted to fact
- No remote publication or production operation without the appropriate R2 decision
