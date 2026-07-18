# Security Boundary

## Trust zones

1. Git repository and local working tree
2. Immutable Raw Vault outside Git
3. Rebuildable derived data
4. Approved external sources and LLM/API providers
5. Human exception boundary for R2 actions

## Allowed autonomous local actions

- Read and edit repository files
- Execute approved offline tests and checks
- Create local branches and commits
- Merge locally after independent Claude review
- Run Codex in `workspace-write` with network disabled
- Generate local reports and fixtures

## Human-required R2 actions

- Remote Git push or protected-branch update
- Release, tag publication, deployment, or production operation
- New credentials or paid enrollment
- Destructive migration, deletion, overwrite, or retention change
- Security permission or sandbox relaxation
- Ambiguous source terms or personal-data handling
- Production signal promotion

## Denied actions

- Access-control bypass
- CAPTCHA bypass
- Terms circumvention
- Impersonation
- Private-account access
- Personal tracking
- Stolen or confidential leaked data
- Autonomous trading
- Provenance concealment

Unknown status fails closed only for the risky action. Unrelated R0/R1 work should continue.
