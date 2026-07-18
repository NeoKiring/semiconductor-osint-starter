from __future__ import annotations

import json
from pathlib import Path
from threading import Lock
from typing import Any

from .models import TaskRuntimeState


class StateStore:
    def __init__(self, root: Path, plan_id: str) -> None:
        self.base = root / ".orchestrator" / "state" / plan_id
        self.base.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()

    def task_path(self, task_id: str) -> Path:
        return self.base / f"{task_id}.json"

    def save(self, state: TaskRuntimeState) -> None:
        with self._lock:
            target = self.task_path(state.task_id)
            temp = target.with_suffix(".tmp")
            temp.write_text(json.dumps(state.to_dict(), indent=2), encoding="utf-8")
            temp.replace(target)

    def load(self, task_id: str) -> TaskRuntimeState:
        path = self.task_path(task_id)
        if not path.exists():
            return TaskRuntimeState(task_id=task_id)
        return TaskRuntimeState(**json.loads(path.read_text(encoding="utf-8")))

    def event(self, task_id: str, event: dict[str, Any]) -> None:
        events = self.base.parent.parent / "events" / self.base.name
        events.mkdir(parents=True, exist_ok=True)
        with (events / f"{task_id}.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")
