from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ("pyproject.toml", "CLAUDE.md", "AGENTS.md", "scripts/doctor.py")
VAULT_DIRS = ("raw", "manifests", "derived", "quarantine", "backups", "logs")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepare local repository and external Raw Vault")
    parser.add_argument("--vault-path", type=Path, default=ROOT.parent / "semiconductor-osint-vault")
    parser.add_argument("--check-only", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    missing = [name for name in REQUIRED if not (ROOT / name).exists()]
    if missing:
        print("ERROR: This script is not running from an intact starter repository.", file=sys.stderr)
        for name in missing:
            print(f"  missing: {ROOT / name}", file=sys.stderr)
        return 2

    print(f"Repository root: {ROOT}")
    print(f"Python: {sys.version.split()[0]}")
    print(f"Git: {shutil.which('git') or 'not found'}")
    print(f"Claude: {shutil.which('claude') or 'not found'}")
    print(f"Codex: {shutil.which('codex') or 'not found'}")

    vault = args.vault_path.expanduser().resolve()
    print(f"External vault: {vault}")
    if args.check_only:
        return 0

    for directory in VAULT_DIRS:
        (vault / directory).mkdir(parents=True, exist_ok=True)

    env_path = ROOT / ".env"
    if not env_path.exists():
        relative_or_absolute = os.path.relpath(vault, ROOT)
        env_path.write_text(
            f"OSINT_VAULT_PATH={relative_or_absolute}\nOSINT_TIMEZONE=Asia/Tokyo\nOSINT_LOG_LEVEL=INFO\n",
            encoding="utf-8",
        )
        print(f"Created local {env_path.name}; it is ignored by Git and denied to agents.")
    else:
        print("Existing .env was preserved.")

    print("Bootstrap completed without installing network packages.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
