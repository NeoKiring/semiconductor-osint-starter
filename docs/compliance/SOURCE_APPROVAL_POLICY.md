# Source Qualification Policy

The term **qualification** is used instead of blanket human approval.

## AI qualification

Claude may set `qualified_manual` or `qualified_automated` when:

- Publisher is identifiable and official or otherwise accountable
- Access is public without bypass
- Terms and storage conditions are clear
- Automated access uses documented RSS/API or explicitly permitted access
- No personal/sensitive data is targeted
- Rate limits and provenance are recorded
- No material new cost is introduced

Decision method: `ai_policy`.

## Human exception

Only ambiguity triggers R2:

- Public status unclear
- Terms, license, storage, or automation rights unclear
- Credentials or paid enrollment required
- Personal/sensitive data possible
- Potentially non-public information

The source remains `candidate`; unrelated work continues.
