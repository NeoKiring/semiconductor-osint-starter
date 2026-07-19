"""Migrate one plan's orchestrator task state documents to schema version 2."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from semiconductor_osint.orchestration.state_migration import migrate_task_state  # noqa: E402


def _io_path(path: Path) -> Path:
    absolute = path.resolve()
    if os.name == "nt" and not str(absolute).startswith("\\\\?\\"):
        return Path(f"\\\\?\\{absolute}")
    return absolute


def _write_json_atomic(path: Path, document: dict[str, object]) -> None:
    temporary = path.with_name(".state-migration.tmp")
    io_temporary = _io_path(temporary)
    try:
        io_temporary.write_text(
            json.dumps(document, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(io_temporary, _io_path(path))
    except BaseException:
        try:
            io_temporary.unlink()
        except FileNotFoundError:
            pass
        raise


def _plan_id(root: Path, plan: str) -> str:
    candidate = Path(plan)
    if not candidate.is_absolute():
        candidate = root / candidate
    if candidate.is_file():
        document = json.loads(candidate.read_text(encoding="utf-8"))
        return str(document["plan_id"])
    if Path(plan).name != plan or plan in {"", ".", ".."}:
        raise ValueError(f"plan is neither a plan id nor an existing plan file: {plan}")
    return plan


def migrate_plan(root: Path, plan: str, *, dry_run: bool = False) -> list[Path]:
    """Migrate changed JSON files for *plan* and return their paths."""

    plan_id = _plan_id(root, plan)
    state_directory = root / ".orchestrator" / "state" / plan_id
    changed: list[Path] = []
    if not state_directory.exists():
        return changed

    for path in sorted(state_directory.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            raise ValueError(f"task state must be a JSON object: {path}")
        migrated = migrate_task_state(document)
        if migrated == document:
            continue
        changed.append(path)
        print(f"{'would migrate' if dry_run else 'migrated'} {path}")
        if not dry_run:
            _write_json_atomic(path, migrated)
    return changed


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True, help="plan id or plan JSON path")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    migrate_plan(ROOT, args.plan, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
