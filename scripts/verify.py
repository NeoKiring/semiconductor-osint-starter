from __future__ import annotations

import compileall
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(command: list[str]) -> int:
    print("+", " ".join(command))
    return subprocess.run(command, cwd=ROOT, check=False).returncode


def main() -> int:
    checks = [
        [sys.executable, "scripts/doctor.py"],
        [sys.executable, "scripts/policy_check.py"],
        [sys.executable, "scripts/orchestration_check.py"],
    ]
    if any(run(command) != 0 for command in checks):
        return 1
    if not compileall.compile_dir(ROOT / "src", quiet=1):
        return 1
    if run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]) != 0:
        return 1
    print("Verification completed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
