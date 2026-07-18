from __future__ import annotations

import json
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from semiconductor_osint.config import repository_root


@dataclass(frozen=True)
class CheckResult:
    name: str
    ok: bool
    detail: str


REQUIRED_PATHS = (
    "README.md",
    "START_HERE.md",
    "CLAUDE.md",
    "AGENTS.md",
    "PROJECT_CHARTER.md",
    "AUTONOMY_POLICY.md",
    "governance/risk_policy.json",
    "governance/model_routing.json",
    "orchestration/policy.json",
    "orchestration/plans/PLAN-0001-bootstrap.json",
    "scripts/parallel_orchestrator.py",
    "governance/trusted_remote.example.json",
    "pyproject.toml",
    ".claude/settings.json",
    ".codex/config.toml",
    "contracts/templates/task-contract.yaml",
    "schemas/source.schema.json",
    "scripts/bootstrap.py",
)


def run_checks(root: Path | None = None) -> list[CheckResult]:
    root = root or repository_root()
    results: list[CheckResult] = []

    results.append(CheckResult("python", sys.version_info >= (3, 11), platform.python_version()))
    results.append(CheckResult("repository_root", root.is_dir(), str(root)))

    for relative in REQUIRED_PATHS:
        path = root / relative
        results.append(CheckResult(f"required:{relative}", path.exists(), str(path)))

    for relative in (".claude/settings.json", "governance/risk_policy.json", "governance/model_routing.json", "orchestration/policy.json", "orchestration/plans/PLAN-0001-bootstrap.json", "schemas/source.schema.json", "schemas/document.schema.json", "schemas/review-result.schema.json"):
        path = root / relative
        try:
            json.loads(path.read_text(encoding="utf-8"))
            results.append(CheckResult(f"json:{relative}", True, "valid JSON"))
        except (OSError, json.JSONDecodeError) as exc:
            results.append(CheckResult(f"json:{relative}", False, str(exc)))

    for command in ("git", "claude", "codex"):
        resolved = shutil.which(command)
        results.append(CheckResult(f"command:{command}", resolved is not None, resolved or "not found"))

    sensitive_paths = (".env", "secrets", "osint-vault", "vault")
    present = [name for name in sensitive_paths if (root / name).exists()]
    tracked: list[str] = []
    unprotected: list[str] = []

    if (root / ".git").exists():
        completed = subprocess.run(
            ["git", "-C", str(root), "ls-files", "--", *sensitive_paths],
            check=False,
            capture_output=True,
            text=True,
        )
        if completed.returncode == 0:
            tracked = [
                line
                for line in completed.stdout.splitlines()
                if line.strip()
            ]

        for name in present:
            ignored = subprocess.run(
                [
                    "git",
                    "-C",
                    str(root),
                    "check-ignore",
                    "-q",
                    "--no-index",
                    "--",
                    name,
                ],
                check=False,
            )
            if ignored.returncode != 0:
                unprotected.append(name)
    else:
        gitignore = root / ".gitignore"

        if gitignore.exists():
            rules = {
                line.strip()
                for line in gitignore.read_text(
                    encoding="utf-8"
                ).splitlines()
                if line.strip()
                and not line.lstrip().startswith("#")
            }
        else:
            rules = set()

        expected_rules = {
            ".env": {".env", ".env.*"},
            "secrets": {"secrets/"},
            "osint-vault": {"osint-vault/"},
            "vault": {"vault/"},
        }

        for name in present:
            if not (rules & expected_rules[name]):
                unprotected.append(name)

    protected = not tracked and not unprotected

    detail_parts = [
        f"present={','.join(present) or 'none'}"
    ]

    if tracked:
        detail_parts.append(
            f"tracked={','.join(tracked)}"
        )

    if unprotected:
        detail_parts.append(
            f"not_ignored={','.join(unprotected)}"
        )

    results.append(
        CheckResult(
            "sensitive_paths_protected",
            protected,
            "; ".join(detail_parts),
        )
    )

    return results


def render(results: Iterable[CheckResult]) -> str:
    lines = []
    for result in results:
        marker = "PASS" if result.ok else "WARN"
        lines.append(f"[{marker}] {result.name}: {result.detail}")
    return "\n".join(lines)


def required_failures(results: Iterable[CheckResult]) -> list[CheckResult]:
    """Commands are advisory; structural and JSON checks are mandatory."""
    return [
        result
        for result in results
        if not result.ok and not result.name.startswith("command:")
    ]
