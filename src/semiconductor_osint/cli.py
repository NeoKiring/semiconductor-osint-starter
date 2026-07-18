from __future__ import annotations

import argparse
from pathlib import Path

from semiconductor_osint.config import repository_root
from semiconductor_osint.doctor import render, required_failures, run_checks
from semiconductor_osint.governance import validate_all_tasks
from semiconductor_osint.orchestration.models import PlanSpec
from semiconductor_osint.orchestration.planner import build_waves, load_tasks, validate_plan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="osintctl")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor")
    sub.add_parser("policy-check")
    sub.add_parser("orchestration-check")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = repository_root()
    if args.command == "doctor":
        results = run_checks()
        print(render(results))
        return 1 if required_failures(results) else 0
    if args.command == "policy-check":
        results = validate_all_tasks(root)
        for result in results:
            print(f"{result.task_id}: declared={result.declared_tier}, required={result.required_tier}, autonomous={result.executable_without_human}")
        return 1 if any(result.errors for result in results) else 0
    if args.command == "orchestration-check":
        failed = False
        for path in (root / "orchestration/plans").glob("*.json"):
            plan = PlanSpec.load(path)
            tasks = load_tasks(root, plan)
            issues = validate_plan(root, plan, tasks)
            if any(i.severity == "error" for i in issues):
                failed = True
            print(f"{plan.plan_id}: {build_waves(root, plan, tasks)}")
        return 1 if failed else 0
    return 2
