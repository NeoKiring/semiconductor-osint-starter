from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from semiconductor_osint.governance import load_risk_policy, validate_task_contract  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1 or not args[0].startswith("TASK-"):
        print("Usage: python scripts/run_codex_task.py TASK-XXXX", file=sys.stderr)
        return 2

    task_id = args[0]
    task_path = ROOT / "contracts/tasks" / f"{task_id}.yaml"
    if not task_path.exists():
        print(f"Task not found: {task_path}", file=sys.stderr)
        return 3

    result = validate_task_contract(task_path, load_risk_policy(ROOT))
    if result.errors or not result.executable_without_human:
        print(f"Task is not autonomously executable: {result}", file=sys.stderr)
        return 4

    codex = shutil.which("codex")
    if not codex:
        print("Codex CLI is not installed or not on PATH.", file=sys.stderr)
        return 5

    prompt = (
        f"Read AGENTS.md, AUTONOMY_POLICY.md, and {task_path.as_posix()}. "
        "Implement only the authorized task within writable_paths. "
        "Run required tests and prepare the status record. "
        "Do not change risk factors, push, release, deploy, or access secrets."
    )
    completed = subprocess.run(
        [codex, "exec", "--cd", str(ROOT), "--sandbox", "workspace-write", prompt],
        cwd=ROOT,
        check=False,
    )
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
