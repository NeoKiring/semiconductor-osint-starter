from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from semiconductor_osint.governance import validate_all_tasks  # noqa: E402


def main() -> int:
    results = validate_all_tasks(ROOT)
    if not results:
        print("No task contracts found.", file=sys.stderr)
        return 1

    failed = False
    for result in results:
        marker = "PASS" if not result.errors else "FAIL"
        print(
            f"[{marker}] {result.task_id}: declared={result.declared_tier}, "
            f"required={result.required_tier}, autonomous={result.executable_without_human}"
        )
        if result.triggers:
            print(f"  triggers: {', '.join(result.triggers)}")
        for warning in result.warnings:
            print(f"  WARN: {warning}")
        for error in result.errors:
            failed = True
            print(f"  ERROR: {error}", file=sys.stderr)

    if failed:
        return 1
    print("Minimum-human-intervention policy checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
