from __future__ import annotations

import json
import os
from dataclasses import fields
from pathlib import Path
from threading import Lock
from typing import Any

from .models import TaskRuntimeState


def _io_path(path: Path) -> Path:
    """Return an absolute extended-length path where Windows requires one."""

    absolute = path.resolve()
    if os.name == "nt" and not str(absolute).startswith("\\\\?\\"):
        return Path(f"\\\\?\\{absolute}")
    return absolute


class StateStore:
    def __init__(self, root: Path, plan_id: str) -> None:
        self.base = root / ".orchestrator" / "state" / plan_id
        _io_path(self.base).mkdir(parents=True, exist_ok=True)
        self._lock = Lock()

    def task_path(self, task_id: str) -> Path:
        return self.base / f"{task_id}.json"

    def save(self, state: TaskRuntimeState) -> None:
        with self._lock:
            target = self.task_path(state.task_id)
            temp = target.with_suffix(".tmp")
            io_temp = _io_path(temp)
            io_target = _io_path(target)
            io_temp.write_text(
                json.dumps(state.to_dict(), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            os.replace(io_temp, io_target)

    def load(self, task_id: str) -> TaskRuntimeState:
        path = self.task_path(task_id)
        io_path = _io_path(path)
        if not io_path.exists():
            return TaskRuntimeState(task_id=task_id)
        document = json.loads(io_path.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            raise ValueError(f"task state must be a JSON object: {path}")
        document.setdefault("state_schema_version", "1")
        known_fields = {item.name for item in fields(TaskRuntimeState)}
        values = {key: value for key, value in document.items() if key in known_fields}
        return TaskRuntimeState(**values)

    def event(self, task_id: str, event: dict[str, Any]) -> None:
        events = self.base.parent.parent / "events" / self.base.name
        events.mkdir(parents=True, exist_ok=True)
        with (events / f"{task_id}.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")
