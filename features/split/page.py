from pathlib import Path

from PySide6.QtWidgets import (
    QButtonGroup,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from pdf.result import PdfOpResult
from pdf.service import PdfService
from pdf.split_limits import (
    SPLIT_MAX_RANGES,
    check_split_hard_limits,
    expected_output_count,
    inspect_pdf_for_split,
    validate_ranges,
)
from pdf.split_mode import SplitMode
from jobs.models import TaskRecord, TaskType
from jobs.queue import SerialTaskQueue
from ui.dialogs import show_tip
from ui.widgets import PathPickRow, PdfFeaturePage


class SplitPage(PdfFeaturePage):
    page_title = "拆分"
    page_hint = (
        "三种拆分方式互斥；页码区间每组输出一个 PDF；不支持加密 PDF；同名文件将被覆盖。"
    )

    def __init__(
        self,
        pdf_service: PdfService,
        task_queue: SerialTaskQueue,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(pdf_service, task_queue, parent)
        self._auto_output_path = ""
        self._page_count: int | None = None
        self._last_accepted_path = ""
        self._last_accepted_page_count: int | None = None
        self._range_rows: list[tuple[QWidget, QLineEdit, QLineEdit, QPushButton]] = []
        self.run_button.setText("开始拆分")

        self.file_row = PathPickRow(mode="open_file")
        self.page_count_label = QLabel("—")
        self.output_row = PathPickRow(mode="directory")

        self.every_page_radio = QRadioButton("每一页")
        self.every_n_radio = QRadioButton("每 N 页")
        self.ranges_radio = QRadioButton("页码区间")
        self._mode_group = QButtonGroup(self)
        self._mode_group.addButton(self.every_page_radio, 0)
        self._mode_group.addButton(self.every_n_radio, 1)
        self._mode_group.addButton(self.ranges_radio, 2)
        self.every_page_radio.setChecked(True)

        mode_row = QWidget()
        mode_layout = QHBoxLayout(mode_row)
        mode_layout.setContentsMargins(0, 0, 0, 0)
        mode_layout.setSpacing(16)
        mode_layout.addWidget(self.every_page_radio)
        mode_layout.addWidget(self.every_n_radio)
        mode_layout.addWidget(self.ranges_radio)
        mode_layout.addStretch()

        self.param_stack = QStackedWidget()
        self.param_stack.addWidget(QWidget())
        self.param_stack.addWidget(self._build_every_n_panel())
        self.param_stack.addWidget(self._build_ranges_panel())
        self._add_range_row()

        self.file_row.path_changed.connect(self._on_input_changed)
        self._mode_group.idToggled.connect(self._on_mode_toggled)

        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)
        form.addRow("PDF 文件", self.file_row)
        form.addRow("总页数", self.page_count_label)
        form.addRow("输出目录", self.output_row)
        form.addRow("拆分方式", mode_row)
        form.addRow(self.param_stack)
        self._build_layout(form)

    def _build_every_n_panel(self) -> QWidget:
        panel = QWidget()
        form = QFormLayout(panel)
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)
        self.every_n_edit = QLineEdit()
        self.every_n_edit.setText("1")
        self.every_n_edit.setPlaceholderText("正整数，至少为 1")
        self.every_n_edit.setMaximumWidth(120)
        field = QWidget()
        field_layout = QHBoxLayout(field)
        field_layout.setContentsMargins(0, 0, 0, 0)
        field_layout.setSpacing(8)
        suffix = QLabel("页 / 份")
        suffix.setStyleSheet("color: #6b7c93;")
        field_layout.addWidget(self.every_n_edit)
        field_layout.addWidget(suffix)
        field_layout.addStretch()
        form.addRow("每隔页数", field)
        return panel

    def _build_ranges_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.range_list_layout = QVBoxLayout()
        self.range_list_layout.setContentsMargins(0, 0, 0, 0)
        self.range_list_layout.setSpacing(8)
        layout.addLayout(self.range_list_layout)
        self.add_range_button = QPushButton("添加区间")
        self.add_range_button.setObjectName("secondaryButton")
        self.add_range_button.clicked.connect(lambda: self._add_range_row())
        layout.addWidget(self.add_range_button)
        return panel

    def _on_mode_toggled(self, button_id: int, checked: bool) -> None:
        if checked:
            self.param_stack.setCurrentIndex(button_id)

    def _add_range_row(self, start: str = "", end: str = "") -> None:
        if len(self._range_rows) >= SPLIT_MAX_RANGES:
            self._sync_range_controls()
            return
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        start_edit = QLineEdit(start)
        end_edit = QLineEdit(end)
        start_edit.setPlaceholderText("起始页")
        end_edit.setPlaceholderText("结束页")
        delete_btn = QPushButton("删除")
        delete_btn.setObjectName("secondaryButton")
        layout.addWidget(start_edit, stretch=1)
        layout.addWidget(end_edit, stretch=1)
        layout.addWidget(delete_btn)
        self.range_list_layout.addWidget(row)
        self._range_rows.append((row, start_edit, end_edit, delete_btn))
        delete_btn.clicked.connect(lambda: self._remove_range_row(row))
        self._sync_range_controls()

    def _remove_range_row(self, row: QWidget) -> None:
        if len(self._range_rows) <= 1:
            _, start_edit, end_edit, _ = self._range_rows[0]
            start_edit.clear()
            end_edit.clear()
            return
        for index, (widget, *_rest) in enumerate(self._range_rows):
            if widget is row:
                self._range_rows.pop(index)
                self.range_list_layout.removeWidget(widget)
                widget.deleteLater()
                break
        self._sync_range_controls()

    def _sync_range_controls(self) -> None:
        only_one = len(self._range_rows) <= 1
        for _widget, _start, _end, delete_btn in self._range_rows:
            delete_btn.setEnabled(not only_one)
        self.add_range_button.setEnabled(len(self._range_rows) < SPLIT_MAX_RANGES)

    def _reset_range_rows(self) -> None:
        for widget, *_rest in list(self._range_rows):
            self.range_list_layout.removeWidget(widget)
            widget.deleteLater()
        self._range_rows.clear()
        self._add_range_row()

    def _reset_fields(self) -> None:
        self.file_row.clear()
        self.output_row.clear()
        self._auto_output_path = ""
        self._page_count = None
        self._last_accepted_path = ""
        self._last_accepted_page_count = None
        self.page_count_label.setText("—")
        self.every_n_edit.setText("1")
        self._reset_range_rows()
        self.every_page_radio.setChecked(True)

    def _on_input_changed(self, path: str) -> None:
        if not path:
            self._page_count = None
            self.page_count_label.setText("—")
            return
        count, err = inspect_pdf_for_split(path)
        if err is not None:
            show_tip(self, err)
            if self._last_accepted_path:
                self.file_row.set_path(self._last_accepted_path)
                self._page_count = self._last_accepted_page_count
                if self._last_accepted_page_count is not None:
                    self.page_count_label.setText(
                        f"共 {self._last_accepted_page_count} 页"
                    )
                else:
                    self.page_count_label.setText("—")
            else:
                self.file_row.clear()
                self._page_count = None
                self.page_count_label.setText("—")
            return
        self._last_accepted_path = path
        self._last_accepted_page_count = count
        self._page_count = count
        self.page_count_label.setText(f"共 {count} 页")
        current = self.output_row.path()
        if current and current != self._auto_output_path:
            return
        auto = str(Path(path).parent)
        self._auto_output_path = auto
        self.output_row.set_path(auto)

    def _current_mode(self) -> SplitMode:
        if self.every_n_radio.isChecked():
            return SplitMode.EVERY_N
        if self.ranges_radio.isChecked():
            return SplitMode.RANGES
        return SplitMode.EVERY_PAGE

    def _collect_ranges(self) -> list[tuple[int, int]] | None:
        result: list[tuple[int, int]] = []
        for _widget, start_edit, end_edit, _delete in self._range_rows:
            start_text = start_edit.text().strip()
            end_text = end_edit.text().strip()
            if not start_text or not end_text:
                show_tip(self, "请填写每一组页码区间")
                return None
            try:
                start = int(start_text)
                end = int(end_text)
            except ValueError:
                show_tip(self, "页码区间须为整数")
                return None
            result.append((start, end))
        return result

    def _format_params_summary(
        self,
        mode: SplitMode,
        every_n: int | None,
        ranges: list[tuple[int, int]] | None,
    ) -> str:
        if mode is SplitMode.EVERY_PAGE:
            return "每一页"
        if mode is SplitMode.EVERY_N:
            return f"每 {every_n} 页"
        parts = [f"{start}-{end}" for start, end in (ranges or [])]
        return "区间：" + ", ".join(parts)

    def _on_run(self) -> None:
        input_path = self.file_row.path()
        if not input_path:
            show_tip(self, "请选择 PDF 文件")
            return
        if self._reject_if_input_busy(input_path):
            return
        output_dir = self.output_row.path()
        if not output_dir:
            show_tip(self, "请选择输出目录")
            return

        total_pages = self._page_count
        if total_pages is None:
            count, err = inspect_pdf_for_split(input_path)
            if err is not None:
                show_tip(self, err)
                return
            total_pages = count
            self._page_count = count
            self.page_count_label.setText(f"共 {count} 页")

        mode = self._current_mode()
        every_n: int | None = None
        ranges: list[tuple[int, int]] | None = None
        if mode is SplitMode.EVERY_N:
            n_text = self.every_n_edit.text().strip()
            if not n_text:
                show_tip(self, "请填写每隔页数")
                return
            try:
                every_n = int(n_text)
            except ValueError:
                show_tip(self, "每隔页数必须为正整数")
                return
            if every_n < 1:
                show_tip(self, "每隔页数必须为正整数")
                return
        elif mode is SplitMode.RANGES:
            ranges = self._collect_ranges()
            if ranges is None:
                return
            reason = validate_ranges(ranges, total_pages)
            if reason:
                show_tip(self, reason)
                return

        output_count = expected_output_count(
            mode, total_pages=total_pages, every_n=every_n, ranges=ranges
        )
        limit_reason = check_split_hard_limits(
            total_pages=total_pages, output_count=output_count
        )
        if limit_reason:
            show_tip(self, limit_reason)
            return

        queue = self._task_queue
        service = self._pdf_service
        params_summary = self._format_params_summary(mode, every_n, ranges)

        def operation(task: TaskRecord) -> PdfOpResult:
            return service.split(
                input_path,
                output_dir,
                mode,
                every_n=every_n,
                ranges=ranges,
                should_cancel=lambda: bool(
                    queue.store.get(task.id) and queue.store.get(task.id).cancel_requested
                ),
                on_progress=lambda done, total, detail: queue.update_progress(
                    task.id, done, total, message=detail
                ),
            )

        self._enqueue(
            TaskType.SPLIT,
            input_path,
            output_dir,
            operation,
            params_summary=params_summary,
        )
