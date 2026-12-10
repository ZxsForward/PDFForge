from pathlib import Path

from PySide6.QtWidgets import QFormLayout, QLineEdit, QWidget

from fs.output_naming import decrypted_pdf_path
from pdf.encryption_check import inspect_pdf_for_decrypt
from pdf.service import PdfService
from jobs.models import TaskType
from jobs.queue import SerialTaskQueue
from ui.dialogs import ask_confirm, show_tip
from ui.widgets import PathPickRow, PdfFeaturePage


class DecryptPage(PdfFeaturePage):
    page_title = "解密"
    page_hint = "输入当前打开密码，去除保护并导出可直接打开的新 PDF。"

    def __init__(
        self,
        pdf_service: PdfService,
        task_queue: SerialTaskQueue,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(pdf_service, task_queue, parent)
        self._auto_output_path = ""
        self.run_button.setText("开始解密")

        self.file_row = PathPickRow(mode="open_file")
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("当前打开密码")
        self.output_row = PathPickRow(mode="directory")

        self.file_row.path_changed.connect(self._on_input_changed)

        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)
        form.addRow("PDF 文件", self.file_row)
        form.addRow("密码", self.password_edit)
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
        msg = inspect_pdf_for_decrypt(path)
        if msg:
            show_tip(self, msg)
            self.file_row.clear()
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
        msg = inspect_pdf_for_decrypt(input_path)
        if msg:
            show_tip(self, msg)
            return
        password = self.password_edit.text()
        if not password:
            show_tip(self, "请输入密码")
            return
        output_dir = self.output_row.path()
        if not output_dir:
            show_tip(self, "请选择输出目录")
            return
        output_path = decrypted_pdf_path(input_path, output_dir=output_dir)
        if Path(output_path).exists() and not ask_confirm(
            self, f"输出文件已存在，是否覆盖？\n{output_path}"
        ):
            return
        if self._reject_if_input_busy(input_path):
            return
        service = self._pdf_service
        self._enqueue(
            TaskType.DECRYPT,
            input_path,
            output_path,
            lambda task: service.decrypt(input_path, output_path, password),
        )
