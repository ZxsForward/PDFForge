from pathlib import Path

from PySide6.QtWidgets import QFormLayout, QLineEdit, QWidget

from pdf.result import PdfOpResult
from pdf.service import PdfService
from jobs.models import TaskRecord, TaskType
from jobs.queue import SerialTaskQueue
from ui.dialogs import show_tip
from ui.widgets import PathPickRow, PdfFeaturePage


class ImageExtractPage(PdfFeaturePage):
    page_title = "抽取图片"
    page_hint = (
        "抽取 PDF 内嵌入的图片资源（非按页渲染）；"
        "相同图片只导出一份；尽量保留原始格式。"
    )

    def __init__(
        self,
        pdf_service: PdfService,
        task_queue: SerialTaskQueue,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(pdf_service, task_queue, parent)
        self._auto_output_path = ""
        self.run_button.setText("开始抽取")

        self.file_row = PathPickRow(mode="open_file")
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("选填，加密 PDF 时需要")
        self.output_row = PathPickRow(mode="directory")

        self.file_row.path_changed.connect(self._on_input_changed)

        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)
        form.addRow("PDF 文件", self.file_row)
        form.addRow("密码（选填）", self.password_edit)
        form.addRow("输出目录", self.output_row)
        self._build_layout(form)

    def _reset_fields(self) -> None:
        self.file_row.clear()
        self.password_edit.clear()
        self.output_row.clear()
        self._auto_output_path = ""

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

        password = self.password_edit.text() or None
        queue = self._task_queue
        service = self._pdf_service

        def operation(task: TaskRecord) -> PdfOpResult:
            return service.extract_embedded_images(
                input_path,
                output_dir,
                password,
                should_cancel=lambda: bool(
                    queue.store.get(task.id) and queue.store.get(task.id).cancel_requested
                ),
                on_progress=lambda done, total: queue.update_progress(task.id, done, total),
            )

        self._enqueue(TaskType.IMAGE_EXTRACT, input_path, output_dir, operation)
