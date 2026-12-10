from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from jobs.models import TaskRecord, TaskStatus
from jobs.queue import SerialTaskQueue
from ui.dialogs import ask_confirm


def _format_duration(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    minutes, secs = divmod(total, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


class RunningTaskBar(QFrame):
    open_task_list = Signal(str)

    def __init__(self, queue: SerialTaskQueue, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._queue = queue
        self._running_id: str | None = None
        self.setObjectName("runningTaskBar")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.summary_label = QLabel()
        self.summary_label.setObjectName("runningTaskSummary")
        self.cancel_button = QPushButton("取消")
        self.cancel_button.setObjectName("secondaryButton")
        self.cancel_button.setCursor(Qt.CursorShape.ArrowCursor)
        self.cancel_button.clicked.connect(self._on_cancel)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(12)
        layout.addWidget(self.summary_label, stretch=1)
        layout.addWidget(self.cancel_button)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._refresh)

        queue.task_changed.connect(self._refresh)
        queue.queue_changed.connect(self._refresh)
        self.hide()
        self._refresh()

    def _running_task(self) -> TaskRecord | None:
        return next(
            (
                task
                for task in self._queue.store.list_display_order()
                if task.status in (TaskStatus.RUNNING, TaskStatus.CANCELLING)
            ),
            None,
        )

    def _refresh(self, *_args) -> None:
        task = self._running_task()
        if task is None:
            self._running_id = None
            self._timer.stop()
            self.hide()
            return
        self._running_id = task.id
        self.summary_label.setText(self._summary_text(task))
        self.cancel_button.setEnabled(task.status != TaskStatus.CANCELLING)
        self.show()
        if not self._timer.isActive():
            self._timer.start()

    def _summary_text(self, task: TaskRecord) -> str:
        if task.status == TaskStatus.CANCELLING:
            parts = [task.type.label, "取消中"]
            if task.started_at is not None:
                parts.append(_format_duration(time.time() - task.started_at))
            return "  ".join(parts)
        if task.status == TaskStatus.RUNNING and task.message:
            parts = [task.type.label, task.message]
            if task.started_at is not None:
                parts.append(_format_duration(time.time() - task.started_at))
            return "  ".join(parts)
        parts = [task.type.label, Path(task.input_path).name]
        if task.progress_done is not None and task.progress_total is not None:
            parts.append(f"{task.progress_done}/{task.progress_total}")
        if task.started_at is not None:
            parts.append(_format_duration(time.time() - task.started_at))
        return "  ".join(parts)

    def _on_cancel(self) -> None:
        if not self._running_id:
            return
        if not ask_confirm(self, "确定取消该任务？"):
            return
        self._queue.cancel(self._running_id)

    def mousePressEvent(self, event) -> None:
        child = self.childAt(event.position().toPoint()) if event.position() else None
        on_cancel = child is self.cancel_button or (
            child is not None and self.cancel_button.isAncestorOf(child)
        )
        if (
            not on_cancel
            and self._running_id
            and event.button() == Qt.MouseButton.LeftButton
        ):
            self.open_task_list.emit(self._running_id)
        super().mousePressEvent(event)
