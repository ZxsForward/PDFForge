from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.running_task_bar import RunningTaskBar
from app.paths import asset_path
from pdf.pymupdf_service import PyMuPdfService
from pdf.service import PdfService
from jobs.queue import SerialTaskQueue
from features.decrypt import DecryptPage
from features.encrypt import EncryptPage
from features.image_extract import ImageExtractPage
from features.images_to_pdf import ImagesToPdfPage
from features.merge import MergePage
from features.page_export import PageExportPage
from features.split import SplitPage
from features.tasks import TaskListPage
from features.watermark import WatermarkPage
from ui.dialogs import show_tip

FEATURE_ENTRIES = (
    "加密",
    "解密",
    "合并",
    "拆分",
    "加水印",
    "按页出图",
    "按图出页",
    "抽取图片",
    "任务列表",
)


def _app_icon() -> QIcon:
    path = asset_path("assets", "app.ico")
    if path.is_file():
        return QIcon(str(path))
    return QIcon()


class MainWindow(QMainWindow):
    def __init__(
        self,
        pdf_service: PdfService | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._pdf_service = pdf_service or PyMuPdfService()
        self._task_queue = SerialTaskQueue(self)
        self._task_queue.persistence_warning.connect(
            lambda msg: show_tip(self, msg)
        )
        startup = getattr(self._task_queue.store, "startup_warning", None)
        if startup:
            show_tip(self, startup)
        self._current_nav_row = 0

        self.setWindowTitle("PDFForge")
        icon = _app_icon()
        if not icon.isNull():
            self.setWindowIcon(icon)
        self.setMinimumSize(880, 580)
        self.resize(960, 641)

        central = QWidget()
        central.setObjectName("centralRoot")
        root = QHBoxLayout(central)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(16)

        side = QWidget()
        side.setObjectName("sideRail")
        side.setFixedWidth(188)
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(16, 20, 16, 16)
        side_layout.setSpacing(6)

        brand = QLabel("PDFForge")
        brand.setObjectName("brandTitle")
        subtitle = QLabel("本地 PDF 工具")
        subtitle.setObjectName("brandSubtitle")
        side_layout.addWidget(brand)
        side_layout.addWidget(subtitle)
        side_layout.addSpacing(18)

        self._nav = QListWidget()
        self._nav.setObjectName("navList")
        self._nav.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._nav.setSpacing(2)
        side_layout.addWidget(self._nav, stretch=1)

        content = QFrame()
        content.setObjectName("contentPanel")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(28, 24, 28, 24)
        content_layout.setSpacing(12)

        self._stack = QStackedWidget()
        content_layout.addWidget(self._stack, stretch=1)

        pages = (
            EncryptPage(self._pdf_service, self._task_queue),
            DecryptPage(self._pdf_service, self._task_queue),
            MergePage(self._pdf_service, self._task_queue),
            SplitPage(self._pdf_service, self._task_queue),
            WatermarkPage(self._pdf_service, self._task_queue),
            PageExportPage(self._pdf_service, self._task_queue),
            ImagesToPdfPage(self._pdf_service, self._task_queue),
            ImageExtractPage(self._pdf_service, self._task_queue),
            TaskListPage(self._task_queue),
        )
        self._task_page = pages[FEATURE_ENTRIES.index("任务列表")]
        for title, page in zip(FEATURE_ENTRIES, pages, strict=True):
            item = QListWidgetItem(title)
            item.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
            self._nav.addItem(item)
            self._stack.addWidget(page)

        self._running_bar = RunningTaskBar(self._task_queue)
        self._running_bar.open_task_list.connect(self._on_open_task_list)
        content_layout.addWidget(self._running_bar)

        self._nav.currentRowChanged.connect(self._on_nav_changed)
        self._nav.setCurrentRow(0)

        root.addWidget(side)
        root.addWidget(content, stretch=1)
        self.setCentralWidget(central)

    def _on_nav_changed(self, row: int) -> None:
        if row < 0:
            return
        previous = self._stack.widget(self._current_nav_row)
        if isinstance(
            previous,
            (
                EncryptPage,
                DecryptPage,
                MergePage,
                SplitPage,
                WatermarkPage,
                PageExportPage,
                ImagesToPdfPage,
                ImageExtractPage,
            ),
        ):
            previous.reset_form()
        self._stack.setCurrentIndex(row)
        self._current_nav_row = row

    def _on_open_task_list(self, task_id: str) -> None:
        self._nav.setCurrentRow(FEATURE_ENTRIES.index("任务列表"))
        self._task_page.highlight_task(task_id)

    def closeEvent(self, event) -> None:
        self._task_queue.shutdown(3000)
        super().closeEvent(event)

    @property
    def pdf_service(self) -> PdfService:
        return self._pdf_service
