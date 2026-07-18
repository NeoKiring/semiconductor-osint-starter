from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from semiconductor_osint.doctor import render, required_failures, run_checks  # noqa: E402


def main() -> int:
    results = run_checks(ROOT)
    print(render(results))
    failures = required_failures(results)
    if failures:
        print(f"\nStructural failures: {len(failures)}", file=sys.stderr)
        return 1
    print("\nRepository structure is ready. Missing Claude/Codex commands are advisory.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
