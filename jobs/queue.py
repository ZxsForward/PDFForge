from __future__ import annotations

import time
import uuid
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Qt, Signal, Slot

from fs.path_norm import normalize_task_path
from pdf.result import PdfFailureCode, PdfOpFailure, PdfOpResult, PdfOpSuccess
from jobs.json_file_store import JsonFileTaskStore
from jobs.models import TaskRecord, TaskStatus, TaskType
from jobs.store import TaskStore


class _QueueWorker(QObject):
    finished = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.operation: Callable[[TaskRecord], PdfOpResult] | None = None
        self.task: TaskRecord | None = None

    @Slot()
    def run(self) -> None:
        try:
            result = self.operation(self.task)
        except Exception:
            result = PdfOpFailure(code=PdfFailureCode.UNKNOWN, message="操作失败")
        self.finished.emit(result)


class SerialTaskQueue(QObject):
    task_changed = Signal(object)
    queue_changed = Signal()
    persistence_warning = Signal(str)
    _run_requested = Signal()
    _progress = Signal(str, int, int, object)

    def __init__(
        self,
        parent: QObject | None = None,
        *,
        store: TaskStore | None = None,
        history_path: Path | None = None,
    ) -> None:
        super().__init__(parent)
        if store is None:
            self._store = JsonFileTaskStore(
                history_path,
                on_persistence_error=self._on_persistence_error,
            )
        else:
            self._store = store
        self._operations: dict[str, Callable[[TaskRecord], PdfOpResult]] = {}
        self._busy = False
        self._stopping = False
        self._current_task: TaskRecord | None = None

        self._thread = QThread(self)
        self._worker = _QueueWorker()
        self._worker.moveToThread(self._thread)
        self._run_requested.connect(
            self._worker.run, Qt.ConnectionType.QueuedConnection
        )
        self._worker.finished.connect(self._on_worker_finished)
        self._progress.connect(
            self._apply_progress, Qt.ConnectionType.QueuedConnection
        )
        self._last_progress_emit_at = 0.0
        self._thread.start()

    @property
    def store(self) -> TaskStore:
        return self._store

    def _on_persistence_error(self, message: str) -> None:
        self.persistence_warning.emit(message)

    def enqueue(
        self,
        *,
        type: TaskType,
        input_path: str,
        output_path: str,
        operation: Callable[[TaskRecord], PdfOpResult],
        input_paths: list[str] | tuple[str, ...] | None = None,
        params_summary: str = "",
    ) -> str:
        task_id = uuid.uuid4().hex
        if input_paths is not None:
            resolved_paths = tuple(input_paths)
        elif input_path:
            resolved_paths = (input_path,)
        else:
            resolved_paths = ()
        task = TaskRecord(
            id=task_id,
            type=type,
            status=TaskStatus.QUEUED,
            input_path=input_path,
            output_path=output_path,
            created_at=time.time(),
            input_paths=resolved_paths,
            params_summary=params_summary,
        )
        self._operations[task_id] = operation
        self._store.add(task)
        self.task_changed.emit(task)
        self.queue_changed.emit()
        self._pump()
        return task_id

    def cancel(self, task_id: str) -> bool:
        task = self._store.get(task_id)
        if task is None:
            return False
        if task.status == TaskStatus.CANCELLING:
            return True
        ok = self._store.request_cancel(task_id)
        if not ok:
            return False
        updated = self._store.get(task_id)
        if updated is not None:
            self.task_changed.emit(updated)
            if updated.status == TaskStatus.CANCELLED:
                self.queue_changed.emit()
                self._operations.pop(task_id, None)
        return True

    def clear_finished(self) -> None:
        self._store.clear_finished()
        self.queue_changed.emit()

    def has_active_input(self, input_path: str) -> bool:
        """True if a queued/running/cancelling task already uses this input file."""
        key = normalize_task_path(input_path)
        if not key:
            return False
        for task in self._store.list_display_order():
            if task.status not in (
                TaskStatus.QUEUED,
                TaskStatus.RUNNING,
                TaskStatus.CANCELLING,
            ):
                continue
            for path in task.effective_input_paths():
                if normalize_task_path(path) == key:
                    return True
        return False

    def update_progress(
        self,
        task_id: str,
        done: int,
        total: int,
        message: str | None = None,
    ) -> None:
        self._progress.emit(task_id, done, total, message)

    def shutdown(self, timeout_ms: int = 3000) -> None:
        self._stopping = True
        running = next(
            (
                task
                for task in self._store.list_display_order()
                if task.status == TaskStatus.RUNNING
            ),
            None,
        )
        if running is not None:
            self.cancel(running.id)
        if self._thread.isRunning():
            self._thread.quit()
            self._thread.wait(timeout_ms)

    @Slot(str, int, int, object)
    def _apply_progress(
        self,
        task_id: str,
        done: int,
        total: int,
        message: object,
    ) -> None:
        task = self._store.get(task_id)
        if task is None:
            return
        task.progress_done = done
        task.progress_total = total
        if message is not None:
            task.message = str(message)
        self._store.update(task)
        # Throttle UI fan-out: store always updates; notify listeners ~4/s + final.
        now = time.time()
        is_final = total > 0 and done >= total
        if is_final or (now - self._last_progress_emit_at) >= 0.25:
            self._last_progress_emit_at = now
            self.task_changed.emit(task)

    def _pump(self) -> None:
        if self._busy or self._stopping:
            return
        next_task = next(
            (
                task
                for task in self._store.list_display_order()
                if task.status == TaskStatus.QUEUED
            ),
            None,
        )
        if next_task is None:
            return
        operation = self._operations.get(next_task.id)
        if operation is None:
            return
        next_task.status = TaskStatus.RUNNING
        next_task.started_at = time.time()
        self._store.update(next_task)
        self._current_task = next_task
        self._busy = True
        self._worker.operation = operation
        self._worker.task = next_task
        self.task_changed.emit(next_task)
        self.queue_changed.emit()
        self._run_requested.emit()

    @Slot(object)
    def _on_worker_finished(self, result: object) -> None:
        task = self._current_task
        self._current_task = None
        self._busy = False
        self._worker.operation = None
        self._worker.task = None
        if task is not None:
            self._operations.pop(task.id, None)
            task.finished_at = time.time()
            if isinstance(result, PdfOpSuccess):
                task.status = TaskStatus.SUCCESS
                task.message = result.message
            elif isinstance(result, PdfOpFailure):
                task.status = (
                    TaskStatus.CANCELLED
                    if result.code == PdfFailureCode.CANCELLED
                    else TaskStatus.FAILED
                )
                task.message = result.message
            else:
                task.status = TaskStatus.FAILED
                task.message = "操作失败"
            self._store.update(task)
            self.task_changed.emit(task)
            self.queue_changed.emit()
        self._pump()
