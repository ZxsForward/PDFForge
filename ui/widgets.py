from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pdf.result import PdfOpResult
from pdf.service import PdfService
from jobs.models import TaskRecord, TaskType
from jobs.queue import SerialTaskQueue
from ui.dialogs import show_tip


class PathPickRow(QWidget):
    path_changed = Signal(str)

    def __init__(
        self,
        *,
        mode: str = "open_file",
        browse_label: str = "浏览...",
        file_filter: str = "PDF 文件 (*.pdf)",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._mode = mode
        self._file_filter = file_filter
        self._edit = QLineEdit()
        self._edit.setReadOnly(True)
        self.browse_button = QPushButton(browse_label)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(self._edit, stretch=1)
        layout.addWidget(self.browse_button)
        self.browse_button.setObjectName("secondaryButton")
        self._edit.setPlaceholderText("请选择路径…")

        self.browse_button.clicked.connect(self._browse)
        self._edit.textChanged.connect(self.path_changed.emit)

    def path(self) -> str:
        return self._edit.text().strip()

    def set_path(self, path: str) -> None:
        self._edit.setText(path)

    def clear(self) -> None:
        self._edit.clear()

    def clear_selection_and_focus(self) -> None:
        self._edit.deselect()
        self._edit.clearFocus()

    def _browse(self) -> None:
        current = self.path()
        if self._mode == "open_file":
            selected, _ = QFileDialog.getOpenFileName(
                self, "选择 PDF 文件", current, self._file_filter
            )
        elif self._mode == "save_file":
            selected, _ = QFileDialog.getSaveFileName(
                self, "选择输出文件", current, self._file_filter
            )
        elif self._mode == "directory":
            selected = QFileDialog.getExistingDirectory(self, "选择输出目录", current)
        else:
            selected = ""
        if selected:
            self.set_path(selected)


def open_output_location(
    output_path: str,
    *,
    is_dir: bool = False,
    parent: QWidget | None = None,
) -> bool:
    directory = output_path if is_dir else str(Path(output_path).parent)
    path = Path(directory)
    if not path.is_dir():
        show_tip(parent, "输出目录不存在或已被删除")
        return False
    os.startfile(directory)
    return True


class PdfFeaturePage(QWidget):
    page_title = "功能"
    page_hint = ""

    def __init__(
        self,
        pdf_service: PdfService,
        task_queue: SerialTaskQueue,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._pdf_service = pdf_service
        self._task_queue = task_queue

        self.run_button = QPushButton()
        self.run_button.setObjectName("primaryButton")

        self.run_button.clicked.connect(self._on_run)

    def reset_form(self) -> None:
        """Clear page inputs when leaving this feature."""
        self._reset_fields()
        self.run_button.setEnabled(True)
        self._clear_field_focus()

    def _reset_fields(self) -> None:
        raise NotImplementedError

    def _clear_field_focus(self) -> None:
        focused = QApplication.focusWidget()
        if focused is not None:
            focused.clearFocus()
        for edit in self.findChildren(QLineEdit):
            edit.deselect()
            edit.clearFocus()
        self.run_button.setFocus(Qt.FocusReason.OtherFocusReason)

    def _enqueue(
        self,
        type: TaskType,
        input_path: str,
        output_path: str,
        operation: Callable[[TaskRecord], PdfOpResult],
        *,
        input_paths: list[str] | None = None,
        params_summary: str = "",
    ) -> None:
        self._task_queue.enqueue(
            type=type,
            input_path=input_path,
            output_path=output_path,
            operation=operation,
            input_paths=input_paths,
            params_summary=params_summary,
        )
        show_tip(self, "已加入任务队列")

    def _reject_if_input_busy(self, input_path: str) -> bool:
        """If input is already queued/running, tip user and return True."""
        if self._task_queue.has_active_input(input_path):
            show_tip(
                self,
                "该文件正在处理中，请等待当前任务完成或取消后再试",
            )
            return True
        return False

    def _on_run(self) -> None:
        raise NotImplementedError

    def _header_trailing_widget(self) -> QWidget | None:
        return None

    def _build_layout(self, form_layout: QLayout, *, expand_form: bool = False) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        title = QLabel(self.page_title)
        title.setObjectName("pageTitle")
        hint = QLabel(self.page_hint)
        hint.setObjectName("pageHint")
        hint.setWordWrap(True)
        trailing = self._header_trailing_widget()
        if trailing is None:
            root.addWidget(title)
            root.addWidget(hint)
        else:
            header_row = QHBoxLayout()
            header_row.setSpacing(12)
            title_block = QVBoxLayout()
            title_block.setSpacing(4)
            title_block.addWidget(title)
            title_block.addWidget(hint)
            header_row.addLayout(title_block, stretch=1)
            header_row.addWidget(trailing, alignment=Qt.AlignmentFlag.AlignTop)
            root.addLayout(header_row)
        root.addSpacing(6)
        if expand_form:
            root.addLayout(form_layout, stretch=1)
        else:
            root.addLayout(form_layout)
        root.addSpacing(8)
        root.addWidget(self.run_button)
        if not expand_form:
            root.addStretch()
