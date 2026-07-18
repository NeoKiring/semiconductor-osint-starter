from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "governance/trusted_remote.local.json"


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    )
    return result.stdout.strip()


def normalize_remote_url(url: str) -> str:
    value = url.strip()
    # Remove credentials from standard URLs before hashing.
    if "://" in value:
        parts = urlsplit(value)
        host = parts.hostname or ""
        if parts.port:
            host += f":{parts.port}"
        value = urlunsplit((parts.scheme.lower(), host.lower(), parts.path.rstrip("/"), "", ""))
    return value.rstrip("/").removesuffix(".git")


def remote_fingerprint(url: str) -> str:
    return hashlib.sha256(normalize_remote_url(url).encode("utf-8")).hexdigest()


def load_config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def check(remote_name: str, branch: str) -> tuple[bool, str]:
    if not CONFIG.exists():
        return False, "Trusted remote is not configured."
    config = load_config()
    if not config.get("enabled"):
        return False, "Trusted remote is disabled."
    if config.get("repository_exposure") != "private":
        return False, "Only a registered private repository is eligible."
    if remote_name != config.get("remote_name"):
        return False, "Remote name does not match trusted policy."
    url = git("remote", "get-url", remote_name)
    if remote_fingerprint(url) != config.get("remote_url_sha256"):
        return False, "Remote URL fingerprint mismatch."
    if not re.fullmatch(config["allowed_branch_regex"], branch):
        return False, "Branch is not an allowed task branch."
    if branch in {"main", "master"}:
        return False, "Default branches are never eligible."
    return True, "Trusted task-branch push is permitted."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--push", action="store_true")
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--branch")
    args = parser.parse_args(argv)

    branch = args.branch or git("branch", "--show-current")
    ok, message = check(args.remote, branch)
    print(message)
    if not ok:
        return 1
    if args.push:
        return subprocess.run(
            ["git", "push", "--set-upstream", args.remote, branch],
            cwd=ROOT,
            check=False,
        ).returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
