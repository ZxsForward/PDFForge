from pathlib import Path

from PySide6.QtWidgets import QFormLayout, QLabel, QLineEdit, QWidget

from fs.output_naming import watermarked_pdf_path
from pdf.result import PdfOpResult
from pdf.service import PdfService
from pdf.watermark_limits import (
    DEFAULT_WATERMARK_TEXT,
    WATERMARK_PASSWORD_ERROR_TIP,
    check_watermark_hard_limits,
    count_pdf_pages,
)
from jobs.models import TaskRecord, TaskType
from jobs.queue import SerialTaskQueue
from ui.dialogs import ask_confirm, show_tip
from ui.widgets import PathPickRow, PdfFeaturePage


class WatermarkPage(PdfFeaturePage):
    page_title = "加水印"
    page_hint = (
        "每页添加斜向半透明文字水印；加密文件请填写打开密码；"
        "输出为新文件且无打开密码"
    )

    def __init__(
        self,
        pdf_service: PdfService,
        task_queue: SerialTaskQueue,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(pdf_service, task_queue, parent)
        self._auto_output_path = ""
        self._last_accepted_path = ""
        self._last_accepted_page_count: int | None = None
        self.run_button.setText("开始加水印")

        self.file_row = PathPickRow(mode="open_file")
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("选填，加密 PDF 时需要")
        self.watermark_edit = QLineEdit()
        self.watermark_edit.setText(DEFAULT_WATERMARK_TEXT)
        self.page_count_label = QLabel("—")
        self.output_row = PathPickRow(mode="directory")

        self.file_row.path_changed.connect(self._on_input_changed)

        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)
        form.addRow("PDF 文件", self.file_row)
        form.addRow("密码（选填）", self.password_edit)
        form.addRow("水印", self.watermark_edit)
        form.addRow("总页数", self.page_count_label)
        form.addRow("输出目录", self.output_row)
        self._build_layout(form)

    def _reset_fields(self) -> None:
        self.file_row.clear()
        self.password_edit.clear()
        self.watermark_edit.setText(DEFAULT_WATERMARK_TEXT)
        self.output_row.clear()
        self._auto_output_path = ""
        self._last_accepted_path = ""
        self._last_accepted_page_count = None
        self.page_count_label.setText("—")

    def _on_input_changed(self, path: str) -> None:
        if not path:
            self.page_count_label.setText("—")
            return

        count, err = count_pdf_pages(path, None)
        if err is not None:
            if err == WATERMARK_PASSWORD_ERROR_TIP:
                self.page_count_label.setText("—")
                self._last_accepted_path = path
                self._last_accepted_page_count = None
            else:
                show_tip(self, err)
                if self._last_accepted_path:
                    self.file_row.set_path(self._last_accepted_path)
                    if self._last_accepted_page_count is not None:
                        self.page_count_label.setText(
                            f"共 {self._last_accepted_page_count} 页"
                        )
                    else:
                        self.page_count_label.setText("—")
                else:
                    self.file_row.clear()
                    self.page_count_label.setText("—")
                return
        else:
            self.page_count_label.setText(f"共 {count} 页")
            self._last_accepted_path = path
            self._last_accepted_page_count = count

        current = self.output_row.path()
        if current and current != self._auto_output_path:
            return
        auto = str(Path(path).parent)
        self._auto_output_path = auto
        self.output_row.set_path(auto)

    def _on_run(self) -> None:
        input_path = self.file_row.path()
        if not input_path:
            show_tip(self, "请选择 PDF 文件")
            return
        output_dir = self.output_row.path()
        if not output_dir:
            show_tip(self, "请选择输出目录")
            return
        text = self.watermark_edit.text().strip()
        if not text:
            show_tip(self, "请输入水印文案")
            return
        if self._reject_if_input_busy(input_path):
            return

        password = self.password_edit.text() or None
        count, err = count_pdf_pages(input_path, password)
        if err is not None:
            show_tip(self, err)
            return

        limit_reason = check_watermark_hard_limits(total_pages=count)
        if limit_reason:
            show_tip(self, limit_reason)
            return

        output_path = watermarked_pdf_path(input_path, output_dir)
        if Path(output_path).exists() and not ask_confirm(
            self, f"输出文件已存在，是否覆盖？\n{output_path}"
        ):
            return

        queue = self._task_queue
        service = self._pdf_service

        def operation(task: TaskRecord) -> PdfOpResult:
            return service.add_watermark(
                input_path,
                output_path,
                text,
                password=password,
                should_cancel=lambda: bool(
                    queue.store.get(task.id) and queue.store.get(task.id).cancel_requested
                ),
                on_progress=lambda done, total, detail: queue.update_progress(
                    task.id, done, total, message=detail
                ),
            )

        self._enqueue(
            TaskType.WATERMARK,
            input_path,
            output_path,
            operation,
            params_summary=f"水印：{text}",
        )
