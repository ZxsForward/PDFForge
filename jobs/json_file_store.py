from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from jobs.history_io import (
    FINISHED_STATUSES,
    default_task_history_path,
    load_history_document,
    quarantine_corrupt_history,
    write_history_document,
)
from jobs.models import TaskRecord
from jobs.store import InMemoryTaskStore


class JsonFileTaskStore:
    def __init__(
        self,
        path: Path | None = None,
        *,
        on_persistence_error: Callable[[str], None] | None = None,
    ) -> None:
        self._path = path if path is not None else default_task_history_path()
        self._on_persistence_error = on_persistence_error
        self._inner = InMemoryTaskStore(max_finished=None)
        self.startup_warning: str | None = None
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            tasks = load_history_document(self._path)
        except (OSError, ValueError):
            try:
                quarantine_corrupt_history(self._path)
            except OSError:
                pass
            self.startup_warning = "任务历史文件损坏，已忽略。"
            return
        for task in tasks:
            self._inner.add(task)

    def _persist(self) -> None:
        finished = [
            t
            for t in self._inner.list_display_order()
            if t.status in FINISHED_STATUSES
        ]
        try:
            write_history_document(self._path, finished)
        except OSError:
            if self._on_persistence_error is not None:
                self._on_persistence_error("任务历史未能保存。")

    def add(self, task: TaskRecord) -> None:
        self._inner.add(task)
        if task.status in FINISHED_STATUSES:
            self._persist()

    def get(self, task_id: str) -> TaskRecord | None:
        return self._inner.get(task_id)

    def update(self, task: TaskRecord) -> None:
        self._inner.update(task)
        if task.status in FINISHED_STATUSES:
            self._persist()

    def list_display_order(self) -> list[TaskRecord]:
        return self._inner.list_display_order()

    def clear_finished(self) -> None:
        self._inner.clear_finished()
        self._persist()

    def request_cancel(self, task_id: str) -> bool:
        ok = self._inner.request_cancel(task_id)
        if not ok:
            return False
        updated = self._inner.get(task_id)
        if updated is not None and updated.status in FINISHED_STATUSES:
            self._persist()
        return True
