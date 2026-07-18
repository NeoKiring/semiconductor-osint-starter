from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from semiconductor_osint.orchestration.models import PlanSpec  # noqa: E402
from semiconductor_osint.orchestration.planner import build_waves, load_tasks, validate_plan  # noqa: E402


def main() -> int:
    failed = False
    for path in sorted((ROOT / "orchestration/plans").glob("*.json")):
        plan = PlanSpec.load(path)
        tasks = load_tasks(ROOT, plan)
        issues = validate_plan(ROOT, plan, tasks)
        errors = [i for i in issues if i.severity == "error"]
        if errors:
            failed = True
            print(f"[FAIL] {plan.plan_id}")
            for issue in errors:
                print(f"  {issue.message}")
        else:
            waves = build_waves(ROOT, plan, tasks)
            print(f"[PASS] {plan.plan_id}: {len(tasks)} tasks, {len(waves)} waves")
            for index, wave in enumerate(waves, start=1):
                print(f"  wave {index}: {', '.join(wave)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
