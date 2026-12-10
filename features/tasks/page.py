from __future__ import annotations

import math
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from jobs.models import TaskRecord, TaskStatus, TaskType
from jobs.paging import TASK_PAGE_SIZE, TASK_ROW_HEIGHT
from jobs.queue import SerialTaskQueue
from features.tasks.detail_dialog import TaskDetailDialog
from features.tasks.display import (
    format_enqueue_time,
    format_list_enqueue_time,
    format_task_duration,
    short_path_label,
)
from ui.dialogs import ask_confirm
from ui.widgets import open_output_location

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

# 操作放最后：避免嵌入按钮被邻列绘制覆盖（QTableWidget + setCellWidget 的已知问题）
_HEADERS = ("状态", "类型", "入队时间", "耗时", "输出", "操作")
_ACTION_COL = 5
_OUTPUT_COL = 4
_ACTION_COL_WIDTH = 176
# 前四列尽量收窄，把宽度留给输出与操作
_COL_WIDTHS = (56, 64, 92, 52)

_DIRECTORY_OUTPUT_TYPES = frozenset(
    {TaskType.PAGE_EXPORT, TaskType.IMAGE_EXTRACT, TaskType.SPLIT}
)


def _elapsed_text(task: TaskRecord, now: float) -> str:
    if task.status == TaskStatus.QUEUED or task.started_at is None:
        return format_task_duration(None)
    if task.status in (TaskStatus.RUNNING, TaskStatus.CANCELLING):
        return format_task_duration(now - task.started_at)
    if task.finished_at is None:
        return format_task_duration(None)
    return format_task_duration(task.finished_at - task.started_at)


def _can_cancel(task: TaskRecord) -> bool:
    return task.status in (TaskStatus.QUEUED, TaskStatus.RUNNING)


def _can_open_output(task: TaskRecord) -> bool:
    if task.status == TaskStatus.SUCCESS:
        return True
    return (
        task.status == TaskStatus.CANCELLED
        and task.type in _DIRECTORY_OUTPUT_TYPES
        and (task.progress_done or 0) > 0
    )


class TaskListPage(QWidget):
    page_title = "任务列表"
    page_hint = "查看排队、运行中与已结束的任务。可打开详情，或取消 / 打开输出目录。"

    def __init__(
        self,
        task_queue: SerialTaskQueue,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._queue = task_queue
        self._page = 0
        self._page_size = TASK_PAGE_SIZE

        title = QLabel(self.page_title)
        title.setObjectName("pageTitle")
        hint = QLabel(self.page_hint)
        hint.setObjectName("pageHint")
        hint.setWordWrap(True)

        self.clear_finished_button = QPushButton("清空已结束")
        self.clear_finished_button.setObjectName("secondaryButton")
        self.clear_finished_button.clicked.connect(self._on_clear_finished)

        header_row = QHBoxLayout()
        header_row.setSpacing(12)
        title_block = QVBoxLayout()
        title_block.setSpacing(4)
        title_block.addWidget(title)
        title_block.addWidget(hint)
        header_row.addLayout(title_block, stretch=1)
        header_row.addWidget(self.clear_finished_button, alignment=Qt.AlignmentFlag.AlignTop)

        self.table = QTableWidget(0, len(_HEADERS))
        self.table.setObjectName("taskTable")
        self.table.setHorizontalHeaderLabels(list(_HEADERS))
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setWordWrap(True)
        self.table.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(TASK_ROW_HEIGHT)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        # Default window should fit one full page without scrolling.
        self.table.setMinimumHeight(TASK_PAGE_SIZE * TASK_ROW_HEIGHT + 36)

        header = self.table.horizontalHeader()
        header.setObjectName("taskTableHeader")
        header.setHighlightSections(False)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setMinimumSectionSize(40)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(_OUTPUT_COL, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(_ACTION_COL, QHeaderView.ResizeMode.Fixed)
        header.setStretchLastSection(False)
        for col, width in enumerate(_COL_WIDTHS):
            self.table.setColumnWidth(col, width)
        self.table.setColumnWidth(_ACTION_COL, _ACTION_COL_WIDTH)

        self.prev_button = QPushButton("上一页")
        self.next_button = QPushButton("下一页")
        self.prev_button.setObjectName("pagerButton")
        self.next_button.setObjectName("pagerButton")
        self.count_label = QLabel("共 0 条")
        self.count_label.setObjectName("pageLabel")
        self.count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page_label = QLabel("第 1 / 1 页")
        self.page_label.setObjectName("pageLabel")
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.prev_button.clicked.connect(self._on_prev)
        self.next_button.clicked.connect(self._on_next)

        pager = QHBoxLayout()
        pager.setSpacing(8)
        pager.addStretch()
        pager.addWidget(self.count_label)
        pager.addWidget(self.prev_button)
        pager.addWidget(self.page_label)
        pager.addWidget(self.next_button)
        pager.addStretch()

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)
        root.addLayout(header_row)
        root.addWidget(self.table, stretch=1)
        root.addLayout(pager)

        self._queue.task_changed.connect(self.refresh)
        self._queue.queue_changed.connect(self.refresh)
        self.refresh()

    def reset_form(self) -> None:
        return

    def highlight_task(self, task_id: str) -> None:
        tasks = self._queue.store.list_display_order()
        index = next((i for i, task in enumerate(tasks) if task.id == task_id), None)
        if index is None:
            return
        self._page = index // self._page_size
        self.refresh()
        self.table.selectRow(index % self._page_size)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        for col, width in enumerate(_COL_WIDTHS):
            self.table.setColumnWidth(col, width)
        self.table.setColumnWidth(_ACTION_COL, _ACTION_COL_WIDTH)

    def refresh(self, *_args) -> None:
        selected_id = self._selected_task_id()
        tasks = self._queue.store.list_display_order()
        total = len(tasks)
        total_pages = max(1, math.ceil(total / self._page_size) if self._page_size else 1)
        if self._page >= total_pages:
            self._page = total_pages - 1
        if self._page < 0:
            self._page = 0
        start = self._page * self._page_size
        for col, width in enumerate(_COL_WIDTHS):
            self.table.setColumnWidth(col, width)
        self.table.setColumnWidth(_ACTION_COL, _ACTION_COL_WIDTH)
        self._render_rows(tasks[start : start + self._page_size])
        self.count_label.setText(f"共 {total} 条")
        self.page_label.setText(f"第 {self._page + 1} / {total_pages} 页")
        self.prev_button.setEnabled(self._page > 0)
        self.next_button.setEnabled(self._page < total_pages - 1 and total > 0)
        self._restore_selection(selected_id)

    def _selected_task_id(self) -> str | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        item = self.table.item(rows[0].row(), 0)
        if item is None:
            return None
        value = item.data(Qt.ItemDataRole.UserRole)
        return str(value) if value is not None else None

    def _restore_selection(self, task_id: str | None) -> None:
        if not task_id:
            return
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item is not None and item.data(Qt.ItemDataRole.UserRole) == task_id:
                self.table.selectRow(row)
                return

    def _on_clear_finished(self) -> None:
        if not ask_confirm(self, "确定清空已结束的任务？"):
            return
        self._queue.clear_finished()

    def _on_show_detail(self, task_id: str) -> None:
        task = self._queue.store.get(task_id)
        if task is None:
            return
        dlg = TaskDetailDialog(task, self)
        dlg.exec()

    def _on_cancel_task(self, task_id: str) -> None:
        if not ask_confirm(self, "确定取消该任务？"):
            return
        self._queue.cancel(task_id)

    def _on_open_output(self, task_id: str) -> None:
        task = self._queue.store.get(task_id)
        if task is None or not _can_open_output(task):
            return
        open_output_location(
            task.output_path,
            is_dir=task.type in _DIRECTORY_OUTPUT_TYPES,
            parent=self,
        )

    def _make_action_widget(self, task: TaskRecord) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(4)

        detail_btn = QPushButton("详情")
        detail_btn.setObjectName("tableActionButton")
        detail_btn.clicked.connect(lambda _checked=False, tid=task.id: self._on_show_detail(tid))
        layout.addWidget(detail_btn)

        if _can_cancel(task):
            cancel_btn = QPushButton("取消")
            cancel_btn.setObjectName("tableActionButton")
            cancel_btn.setProperty("danger", True)
            cancel_btn.clicked.connect(
                lambda _checked=False, tid=task.id: self._on_cancel_task(tid)
            )
            layout.addWidget(cancel_btn)
        elif _can_open_output(task):
            open_btn = QPushButton("打开目录")
            open_btn.setObjectName("tableActionButton")
            open_btn.clicked.connect(
                lambda _checked=False, tid=task.id: self._on_open_output(tid)
            )
            layout.addWidget(open_btn)

        layout.addStretch()
        return row

    def _render_rows(self, tasks: list[TaskRecord]) -> None:
        now = time.time()
        self.table.clearContents()
        self.table.setRowCount(len(tasks))
        for row, task in enumerate(tasks):
            self.table.setRowHeight(row, TASK_ROW_HEIGHT)
            output_text = short_path_label(task.output_path) or "—"
            output_tip = task.output_path or None
            enqueue_text = format_list_enqueue_time(task.created_at)
            cells = (
                (0, _STATUS_LABELS[task.status], None),
                (1, task.type.label, None),
                (2, enqueue_text, format_enqueue_time(task.created_at)),
                (3, _elapsed_text(task, now), None),
                (_OUTPUT_COL, output_text, output_tip),
            )
            for col, text, tip in cells:
                item = QTableWidgetItem(text)
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                if col == 0:
                    item.setData(Qt.ItemDataRole.UserRole, task.id)
                    item.setForeground(QBrush(QColor(_STATUS_COLORS[task.status])))
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                if tip:
                    item.setToolTip(tip)
                self.table.setItem(row, col, item)

            # Keep an empty selectable item under the action widgets for row selection.
            action_item = QTableWidgetItem("")
            action_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table.setItem(row, _ACTION_COL, action_item)
            self.table.setCellWidget(row, _ACTION_COL, self._make_action_widget(task))
            self.table.resizeRowToContents(row)

    def _on_prev(self) -> None:
        if self._page > 0:
            self._page -= 1
            self.refresh()

    def _on_next(self) -> None:
        self._page += 1
        self.refresh()
