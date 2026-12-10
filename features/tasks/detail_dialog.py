from __future__ import annotations

import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from jobs.models import TaskRecord, TaskStatus
from features.tasks.display import (
    format_clock_time,
    format_enqueue_time,
    format_task_duration,
    input_tooltip,
)

_STATUS_LABELS = {
    TaskStatus.QUEUED: "排队中",
    TaskStatus.RUNNING: "运行中",
    TaskStatus.CANCELLING: "取消中",
    TaskStatus.SUCCESS: "成功",
    TaskStatus.FAILED: "失败",
    TaskStatus.CANCELLED: "已取消",
}

_STATUS_COLORS = {
    TaskStatus.QUEUED: "#4a607a",
    TaskStatus.RUNNING: "#1b6b5a",
    TaskStatus.CANCELLING: "#b45309",
    TaskStatus.SUCCESS: "#1b6b5a",
    TaskStatus.FAILED: "#9b2c2c",
    TaskStatus.CANCELLED: "#8a7355",
}


def _snapshot_duration(task: TaskRecord, now: float) -> str:
    if task.status == TaskStatus.QUEUED or task.started_at is None:
        return format_task_duration(None)
    if task.status in (TaskStatus.RUNNING, TaskStatus.CANCELLING):
        return format_task_duration(now - task.started_at)
    if task.finished_at is None:
        return format_task_duration(None)
    return format_task_duration(task.finished_at - task.started_at)


def _snapshot_end_time(task: TaskRecord) -> str:
    if task.status in (TaskStatus.QUEUED, TaskStatus.RUNNING, TaskStatus.CANCELLING):
        return format_clock_time(None)
    return format_clock_time(task.finished_at)


def _snapshot_start_time(task: TaskRecord) -> str:
    if task.status == TaskStatus.QUEUED:
        return format_clock_time(None)
    return format_clock_time(task.started_at)


def build_task_snapshot_text(task: TaskRecord, *, now: float | None = None) -> str:
    clock = time.time() if now is None else now
    lines = [
        f"状态：{_STATUS_LABELS[task.status]}",
        f"类型：{task.type.label}",
    ]
    if task.params_summary:
        lines.append(f"参数：{task.params_summary}")
    lines.append(f"耗时：{_snapshot_duration(task, clock)}")
    if task.progress_done is not None and task.progress_total is not None:
        lines.append(f"进度：{task.progress_done}/{task.progress_total}")
    input_text = input_tooltip(task) or "—"
    lines.append("输入：")
    for path_line in input_text.splitlines() or ["—"]:
        lines.append(f"  {path_line}")
    output_text = task.output_path or "—"
    lines.append("输出：")
    for path_line in output_text.splitlines() or ["—"]:
        lines.append(f"  {path_line}")
    lines.append(f"说明：{task.message or '—'}")
    lines.append(f"入队时间：{format_enqueue_time(task.created_at)}")
    lines.append(f"开始时间：{_snapshot_start_time(task)}")
    lines.append(f"结束时间：{_snapshot_end_time(task)}")
    return "\n".join(lines)


def _selectable_label(text: str, *, object_name: str = "detailFieldValue") -> QLabel:
    label = QLabel(text)
    label.setObjectName(object_name)
    label.setWordWrap(True)
    label.setTextInteractionFlags(
        Qt.TextInteractionFlag.TextSelectableByMouse
        | Qt.TextInteractionFlag.TextSelectableByKeyboard
    )
    label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    return label


def _kv_row(label: str, value: str, *, value_color: str | None = None) -> QWidget:
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(12)

    key = QLabel(label)
    key.setObjectName("detailFieldLabel")
    key.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
    key.setFixedWidth(80)

    val = _selectable_label(value)
    if value_color:
        val.setStyleSheet(f"color: {value_color}; font-weight: 600;")

    layout.addWidget(key, alignment=Qt.AlignmentFlag.AlignTop)
    layout.addWidget(val, stretch=1)
    return row


def _path_block(title: str, paths_text: str) -> QWidget:
    frame = QFrame()
    frame.setObjectName("detailPathPanel")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(12, 10, 12, 10)
    layout.setSpacing(6)

    heading = QLabel(title)
    heading.setObjectName("detailPathHeading")
    layout.addWidget(heading)

    body = paths_text.strip() if paths_text.strip() else "—"
    value = _selectable_label(body, object_name="detailPathValue")
    font = QFont(value.font())
    font.setFamilies(["Consolas", "Cascadia Mono", "Microsoft YaHei UI", "Segoe UI"])
    font.setPointSize(10)
    value.setFont(font)
    layout.addWidget(value)
    return frame


class TaskDetailDialog(QDialog):
    def __init__(self, task: TaskRecord, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("taskDetailDialog")
        self.setWindowTitle(f"任务详情 — {task.type.label}")
        self.setModal(True)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setMinimumWidth(480)
        self.setMinimumHeight(420)

        app = QApplication.instance()
        if parent is not None and not parent.windowIcon().isNull():
            self.setWindowIcon(parent.windowIcon())
        elif app is not None and not app.windowIcon().isNull():
            self.setWindowIcon(app.windowIcon())

        now = time.time()
        self._snapshot = build_task_snapshot_text(task, now=now)

        scroll = QScrollArea()
        scroll.setObjectName("detailScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        body = QWidget()
        body.setObjectName("detailBody")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(4, 2, 4, 2)
        body_layout.setSpacing(14)

        summary = QFrame()
        summary.setObjectName("detailCard")
        summary_layout = QVBoxLayout(summary)
        summary_layout.setContentsMargins(14, 10, 14, 10)
        summary_layout.setSpacing(4)
        summary_layout.addWidget(
            _kv_row(
                "状态",
                _STATUS_LABELS[task.status],
                value_color=_STATUS_COLORS[task.status],
            )
        )
        summary_layout.addWidget(_kv_row("类型", task.type.label))
        if task.params_summary:
            summary_layout.addWidget(_kv_row("参数", task.params_summary))
        summary_layout.addWidget(_kv_row("耗时", _snapshot_duration(task, now)))
        if task.progress_done is not None and task.progress_total is not None:
            summary_layout.addWidget(
                _kv_row("进度", f"{task.progress_done}/{task.progress_total}")
            )
        summary_layout.addWidget(_kv_row("说明", task.message or "—"))
        body_layout.addWidget(summary)

        body_layout.addWidget(_path_block("输入", input_tooltip(task) or "—"))
        body_layout.addWidget(_path_block("输出", task.output_path or "—"))

        times = QFrame()
        times.setObjectName("detailCard")
        times_layout = QVBoxLayout(times)
        times_layout.setContentsMargins(14, 10, 14, 10)
        times_layout.setSpacing(4)
        times_layout.addWidget(_kv_row("入队时间", format_enqueue_time(task.created_at)))
        times_layout.addWidget(_kv_row("开始时间", _snapshot_start_time(task)))
        times_layout.addWidget(_kv_row("结束时间", _snapshot_end_time(task)))
        body_layout.addWidget(times)
        body_layout.addStretch(1)

        scroll.setWidget(body)

        close_button = QPushButton("关闭")
        close_button.setObjectName("primaryButton")
        close_button.setDefault(True)
        close_button.setMinimumWidth(96)
        close_button.clicked.connect(self.accept)

        actions = QHBoxLayout()
        actions.addStretch(1)
        actions.addWidget(close_button)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(14)
        root.addWidget(scroll, stretch=1)
        root.addLayout(actions)
        self.resize(520, 560)

    def snapshot_text(self) -> str:
        return self._snapshot
