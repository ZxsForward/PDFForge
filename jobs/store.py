from __future__ import annotations

import time
from dataclasses import replace
from typing import Protocol

from jobs.models import TaskRecord, TaskStatus


_FINISHED_STATUSES = frozenset(
    {TaskStatus.SUCCESS, TaskStatus.FAILED, TaskStatus.CANCELLED}
)


class TaskStore(Protocol):
    def add(self, task: TaskRecord) -> None: ...

    def get(self, task_id: str) -> TaskRecord | None: ...

    def update(self, task: TaskRecord) -> None: ...

    def list_display_order(self) -> list[TaskRecord]: ...

    def clear_finished(self) -> None: ...

    def request_cancel(self, task_id: str) -> bool: ...


class InMemoryTaskStore:
    def __init__(self, max_finished: int | None = 50) -> None:
        self._max_finished = max_finished
        self._tasks: dict[str, TaskRecord] = {}

    def add(self, task: TaskRecord) -> None:
        self._tasks[task.id] = task
        if task.status in _FINISHED_STATUSES:
            self._trim_finished()

    def get(self, task_id: str) -> TaskRecord | None:
        return self._tasks.get(task_id)

    def update(self, task: TaskRecord) -> None:
        self._tasks[task.id] = task
        if task.status in _FINISHED_STATUSES:
            self._trim_finished()

    def list_display_order(self) -> list[TaskRecord]:
        running: list[TaskRecord] = []
        queued: list[TaskRecord] = []
        finished: list[TaskRecord] = []

        for task in self._tasks.values():
            if task.status in (TaskStatus.RUNNING, TaskStatus.CANCELLING):
                running.append(task)
            elif task.status == TaskStatus.QUEUED:
                queued.append(task)
            elif task.status in _FINISHED_STATUSES:
                finished.append(task)

        running.sort(key=lambda t: t.started_at or t.created_at)
        queued.sort(key=lambda t: t.created_at)
        finished.sort(key=lambda t: t.finished_at or 0.0, reverse=True)

        return running + queued + finished

    def clear_finished(self) -> None:
        for task_id, task in list(self._tasks.items()):
            if task.status in _FINISHED_STATUSES:
                del self._tasks[task_id]

    def request_cancel(self, task_id: str) -> bool:
        task = self._tasks.get(task_id)
        if task is None:
            return False
        if task.status == TaskStatus.QUEUED:
            self._tasks[task_id] = replace(
                task,
                status=TaskStatus.CANCELLED,
                finished_at=time.time(),
            )
            self._trim_finished()
            return True
        if task.status == TaskStatus.RUNNING:
            # Mutate in place so the queue worker's TaskRecord sees the flag.
            task.cancel_requested = True
            task.status = TaskStatus.CANCELLING
            return True
        if task.status == TaskStatus.CANCELLING:
            return True
        return False

    def _trim_finished(self) -> None:
        if self._max_finished is None:
            return
        finished = [
            task
            for task in self._tasks.values()
            if task.status in _FINISHED_STATUSES
        ]
        if len(finished) <= self._max_finished:
            return
        finished.sort(key=lambda t: t.finished_at or 0.0)
        for task in finished[: len(finished) - self._max_finished]:
            del self._tasks[task.id]
