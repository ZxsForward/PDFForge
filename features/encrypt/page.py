from pathlib import Path

from PySide6.QtWidgets import QFormLayout, QLineEdit, QWidget

from fs.output_naming import encrypted_pdf_path
from pdf.service import PdfService
from jobs.models import TaskType
from jobs.queue import SerialTaskQueue
from ui.dialogs import ask_confirm, show_tip
from ui.widgets import PathPickRow, PdfFeaturePage


class EncryptPage(PdfFeaturePage):
    page_title = "加密"
    page_hint = "为 PDF 设置打开密码，生成受保护的新文件（默认不覆盖原文件）。"

    def __init__(
        self,
        pdf_service: PdfService,
        task_queue: SerialTaskQueue,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(pdf_service, task_queue, parent)
        self._auto_output_path = ""
        self.run_button.setText("开始加密")

        self.file_row = PathPickRow(mode="open_file")
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("设置打开密码")
        self.confirm_edit = QLineEdit()
        self.confirm_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_edit.setPlaceholderText("再输入一次")
        self.output_row = PathPickRow(mode="directory")

        self.file_row.path_changed.connect(self._on_input_changed)

        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)
        form.addRow("PDF 文件", self.file_row)
        form.addRow("密码", self.password_edit)
        form.addRow("确认密码", self.confirm_edit)
        form.addRow("输出目录", self.output_row)
        self._build_layout(form)

    def _reset_fields(self) -> None:
        self.file_row.clear()
        self.password_edit.clear()
        self.confirm_edit.clear()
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
        password = self.password_edit.text()
        if password != self.confirm_edit.text():
            show_tip(self, "两次密码不一致")
            return
        if not password:
            show_tip(self, "请输入密码")
            return
        output_dir = self.output_row.path()
        if not output_dir:
            show_tip(self, "请选择输出目录")
            return
        output_path = encrypted_pdf_path(input_path, output_dir=output_dir)
        if Path(output_path).exists() and not ask_confirm(
            self, f"输出文件已存在，是否覆盖？\n{output_path}"
        ):
            return
        if self._reject_if_input_busy(input_path):
            return
        service = self._pdf_service
        self._enqueue(
            TaskType.ENCRYPT,
            input_path,
            output_path,
            lambda task: service.encrypt(input_path, output_path, password),
        )
