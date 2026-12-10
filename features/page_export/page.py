from pathlib import Path
import threading

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QFormLayout, QLineEdit, QWidget

from fs.output_naming import ImageExportFormat
from pdf.export_limits import estimate_pdf_page_sizes_pt, suggest_export_dpi
from pdf.result import PdfOpFailure, PdfOpResult
from pdf.service import PdfService
from jobs.models import TaskRecord, TaskType
from jobs.queue import SerialTaskQueue
from ui.dialogs import ask_confirm, show_tip
from ui.widgets import PathPickRow, PdfFeaturePage


class PageExportPage(PdfFeaturePage):
    page_title = "按页出图"
    page_hint = "将每一页渲染为图片，可选择 PNG/JPG 与分辨率。"
    _preflight_done = Signal(object)

    def __init__(
        self,
        pdf_service: PdfService,
        task_queue: SerialTaskQueue,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(pdf_service, task_queue, parent)
        self._auto_output_path = ""
        self._preflight_busy = False
        self._pending_export: dict | None = None
        self._preflight_done.connect(self._on_preflight_finished)
        self.run_button.setText("开始导出")

        self.file_row = PathPickRow(mode="open_file")
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("选填，加密 PDF 时需要")
        self.output_row = PathPickRow(mode="directory")

        self.format_combo = QComboBox()
        self.format_combo.setObjectName("formCombo")
        self.format_combo.setMinimumHeight(36)
        # Store plain strings — Qt may coerce str-Enum userData to str.
        self.format_combo.addItem("PNG", ImageExportFormat.PNG.value)
        self.format_combo.addItem("JPG", ImageExportFormat.JPG.value)

        self.dpi_combo = QComboBox()
        self.dpi_combo.setObjectName("formCombo")
        self.dpi_combo.setMinimumHeight(36)
        for dpi in (72, 144, 300, 600):
            self.dpi_combo.addItem(f"{dpi} DPI", dpi)

        self.file_row.path_changed.connect(self._on_input_changed)

        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)
        form.addRow("PDF 文件", self.file_row)
        form.addRow("密码（选填）", self.password_edit)
        form.addRow("输出目录", self.output_row)
        form.addRow("图片格式", self.format_combo)
        form.addRow("分辨率", self.dpi_combo)
        self._build_layout(form)

    def _reset_fields(self) -> None:
        self.file_row.clear()
        self.password_edit.clear()
        self.output_row.clear()
        self._auto_output_path = ""
        self.format_combo.setCurrentIndex(0)
        self.dpi_combo.setCurrentIndex(0)

    def reset_form(self) -> None:
        self._pending_export = None
        self._preflight_busy = False
        super().reset_form()

    def _on_input_changed(self, path: str) -> None:
        if not path:
            return
        current = self.output_row.path()
        if current and current != self._auto_output_path:
            return
        auto = str(Path(path).parent)
        self._auto_output_path = auto
        self.output_row.set_path(auto)

    def _on_run(self) -> None:
        if self._preflight_busy:
            show_tip(self, "正在检查分辨率，请稍候")
            return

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

        fmt = ImageExportFormat(str(self.format_combo.currentData()))
        dpi = int(self.dpi_combo.currentData())
        password = self.password_edit.text() or None
        self._pending_export = {
            "input_path": input_path,
            "output_dir": output_dir,
            "fmt": fmt,
            "dpi": dpi,
            "password": password,
        }
        self._start_preflight(input_path, password)

    def _start_preflight(self, input_path: str, password: str | None) -> None:
        self._preflight_busy = True
        self.run_button.setEnabled(False)

        def work() -> None:
            result = estimate_pdf_page_sizes_pt(input_path, password)
            self._preflight_done.emit(result)

        threading.Thread(target=work, daemon=True).start()

    def _on_preflight_finished(self, sizes_or_failure: object) -> None:
        self._preflight_busy = False
        self.run_button.setEnabled(True)
        pending = self._pending_export
        self._pending_export = None
        if pending is None:
            return

        if isinstance(sizes_or_failure, PdfOpFailure):
            show_tip(self, sizes_or_failure.message)
            return

        sizes = sizes_or_failure
        assert isinstance(sizes, list)
        dpi = int(pending["dpi"])
        suggestion = suggest_export_dpi(sizes, dpi)
        if not suggestion.ok and suggestion.suggested_dpi is None:
            show_tip(self, suggestion.message)
            return
        if not suggestion.ok:
            if not ask_confirm(
                self,
                f"用建议 DPI（{suggestion.suggested_dpi}）导出？",
            ):
                return
            dpi = int(suggestion.suggested_dpi)

        input_path = str(pending["input_path"])
        if self._reject_if_input_busy(input_path):
            return

        output_dir = str(pending["output_dir"])
        fmt = pending["fmt"]
        password = pending["password"]
        queue = self._task_queue
        service = self._pdf_service

        def operation(task: TaskRecord) -> PdfOpResult:
            return service.export_pages_as_images(
                input_path,
                output_dir,
                fmt,
                dpi,
                password,
                should_cancel=lambda: bool(
                    queue.store.get(task.id) and queue.store.get(task.id).cancel_requested
                ),
                on_progress=lambda done, total: queue.update_progress(task.id, done, total),
            )

        self._enqueue(TaskType.PAGE_EXPORT, input_path, output_dir, operation)
