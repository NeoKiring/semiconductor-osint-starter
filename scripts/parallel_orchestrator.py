from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from semiconductor_osint.orchestration.models import PlanSpec  # noqa: E402
from semiconductor_osint.orchestration.scheduler import ParallelScheduler  # noqa: E402


def scheduler(path: str) -> ParallelScheduler:
    plan_path = Path(path)
    if not plan_path.is_absolute():
        plan_path = ROOT / plan_path
    return ParallelScheduler(ROOT, PlanSpec.load(plan_path))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "waves", "status", "cleanup", "recover", "summary"):
        p = sub.add_parser(name)
        p.add_argument("--plan", required=True)
        if name == "cleanup":
            p.add_argument("--force", action="store_true")
    run = sub.add_parser("run")
    run.add_argument("--plan", required=True)
    run.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    sched = scheduler(args.plan)

    if args.command == "validate":
        issues = sched.validate()
        for item in issues:
            print(item)
        return 1 if any(x.startswith("error:") for x in issues) else 0
    if args.command == "waves":
        print(json.dumps(sched.describe(), indent=2))
        return 0
    if args.command == "status":
        print(json.dumps(sched.status(), indent=2))
        return 0
    if args.command == "run":
        print(json.dumps([s.to_dict() for s in sched.run(dry_run=args.dry_run)], indent=2))
        return 0
    if args.command == "cleanup":
        sched.cleanup(force=args.force)
        return 0
    if args.command == "recover":
        print(json.dumps(sched.resume_decisions(), indent=2))
        return 0
    if args.command == "summary":
        try:
            json_path, markdown_path = sched.write_completion_summary()
        except OSError as error:
            print(f"summary write failed: {error}", file=sys.stderr)
            return 1
        print(json_path)
        print(markdown_path)
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
