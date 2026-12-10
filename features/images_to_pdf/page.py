from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from fs.desktop import user_desktop_dir
from fs.output_naming import images_to_pdf_path
from fs.path_norm import normalize_task_path
from pdf.images_to_pdf_limits import (
    AddBatchRejection,
    ImageListItemInfo,
    inspect_image_for_list,
    is_supported_image_path,
    validate_images_add_batch,
)
from pdf.merge_limits import format_file_size
from pdf.result import PdfOpResult
from pdf.service import PdfService
from jobs.models import TaskRecord, TaskType
from jobs.queue import SerialTaskQueue
from ui.dialogs import ask_confirm, show_tip
from ui.widgets import PathPickRow, PdfFeaturePage

_ITEM_FLAGS = (
    Qt.ItemFlag.ItemIsEnabled
    | Qt.ItemFlag.ItemIsSelectable
    | Qt.ItemFlag.ItemIsDragEnabled
)

_ROW_HEIGHT = 40
_IMAGE_FILE_FILTER = "图片 (*.png *.jpg *.jpeg);;所有文件 (*.*)"


class _ImagesToPdfFileTable(QTableWidget):
    files_dropped = Signal(list)
    reorder_dropped = Signal(int, int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(0, 3, parent)
        self.setObjectName("taskTable")
        self.setHorizontalHeaderLabels(["序号", "路径", "大小"])
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setWordWrap(True)
        self.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        # CopyAction: InternalMove would let Qt clear source cells after drop.
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(_ROW_HEIGHT)
        self.setMinimumHeight(220)
        header = self.horizontalHeader()
        header.setObjectName("taskTableHeader")
        header.setHighlightSections(False)
        header.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(0, 56)
        self.setColumnWidth(2, 88)
        self._drag_row = -1

    def mousePressEvent(self, event) -> None:
        self._drag_row = self.indexAt(event.position().toPoint()).row()
        super().mousePressEvent(event)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls() or event.source() is self:
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasUrls() or event.source() is self:
            event.acceptProposedAction()
            return
        super().dragMoveEvent(event)

    def dropEvent(self, event) -> None:
        mime = event.mimeData()
        if mime.hasUrls():
            paths = [
                url.toLocalFile()
                for url in mime.urls()
                if url.isLocalFile() and url.toLocalFile()
            ]
            if paths:
                self.files_dropped.emit(paths)
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            return
        to_row = self.indexAt(event.position().toPoint()).row()
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
        self.reorder_dropped.emit(self._drag_row, to_row)


class ImagesToPdfPage(PdfFeaturePage):
    page_title = "按图出页"
    page_hint = (
        "当前支持 PNG、JPG/JPEG；多图按列表顺序合成一个 PDF，每图一页；页面尺寸随图片。\n"
        "支持拖入添加文件，也可拖拽调整列表顺序。"
    )

    def __init__(
        self,
        pdf_service: PdfService,
        task_queue: SerialTaskQueue,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(pdf_service, task_queue, parent)
        self._items: list[ImageListItemInfo] = []
        self._auto_output_path = ""
        self.run_button.setText("开始转换")
        self.setAcceptDrops(True)

        self.table = _ImagesToPdfFileTable()
        self.table.files_dropped.connect(self._try_add_paths)
        self.table.reorder_dropped.connect(self._on_reorder_dropped)

        self.add_button = QPushButton("添加文件")
        self.add_button.setObjectName("secondaryButton")
        self.remove_button = QPushButton("移除")
        self.remove_button.setObjectName("secondaryButton")
        self.clear_button = QPushButton("清空列表")
        self.clear_button.setObjectName("secondaryButton")
        self.move_up_button = QPushButton("上移")
        self.move_up_button.setObjectName("secondaryButton")
        self.move_down_button = QPushButton("下移")
        self.move_down_button.setObjectName("secondaryButton")

        self.add_button.clicked.connect(self._on_add_files)
        self.remove_button.clicked.connect(self._on_remove)
        self.clear_button.clicked.connect(self._on_clear)
        self.move_up_button.clicked.connect(lambda: self._move_selected(-1))
        self.move_down_button.clicked.connect(lambda: self._move_selected(1))

        self.output_row = PathPickRow(mode="directory")
        self._fill_auto_output()

        list_box = QWidget()
        list_layout = QVBoxLayout(list_box)
        list_layout.setContentsMargins(0, 0, 0, 0)
        list_layout.setSpacing(8)
        list_layout.addWidget(self.table, stretch=1)
        button_row = QHBoxLayout()
        button_row.setSpacing(8)
        button_row.addWidget(self.add_button)
        button_row.addWidget(self.remove_button)
        button_row.addWidget(self.move_up_button)
        button_row.addWidget(self.move_down_button)
        button_row.addStretch()
        list_layout.addLayout(button_row)

        list_form = QFormLayout()
        list_form.setHorizontalSpacing(16)
        list_form.setVerticalSpacing(12)
        list_form.addRow("文件列表", list_box)

        out_form = QFormLayout()
        out_form.setHorizontalSpacing(16)
        out_form.setVerticalSpacing(12)
        out_form.addRow("输出目录", self.output_row)

        body = QVBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(12)
        body.addLayout(list_form, stretch=1)
        body.addLayout(out_form)
        self._build_layout(body, expand_form=True)

    def _header_trailing_widget(self) -> QWidget | None:
        return self.clear_button

    def set_items_for_test(self, items: list[ImageListItemInfo]) -> None:
        self._items = list(items)
        self._refresh_table()

    def _reset_fields(self) -> None:
        self._items = []
        self._refresh_table()
        self._fill_auto_output()

    def _fill_auto_output(self) -> None:
        auto = str(user_desktop_dir())
        self._auto_output_path = auto
        self.output_row.set_path(auto)

    def _refresh_table(self, select_row: int | None = None) -> None:
        current = self.table.currentRow() if select_row is None else select_row
        self.table.setRowCount(len(self._items))
        for row, item in enumerate(self._items):
            index_item = QTableWidgetItem(str(row + 1))
            index_item.setFlags(_ITEM_FLAGS)
            index_item.setTextAlignment(
                Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter
            )
            path_item = QTableWidgetItem(item.path)
            path_item.setFlags(_ITEM_FLAGS)
            path_item.setToolTip(item.path)
            path_item.setTextAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            size_item = QTableWidgetItem(format_file_size(item.size_bytes))
            size_item.setFlags(_ITEM_FLAGS)
            size_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            self.table.setItem(row, 0, index_item)
            self.table.setItem(row, 1, path_item)
            self.table.setItem(row, 2, size_item)
            self.table.setRowHeight(row, _ROW_HEIGHT)
        if self._items:
            row = current if 0 <= current < len(self._items) else 0
            self.table.selectRow(row)
        else:
            self.table.clearSelection()

    def _try_add_paths(self, candidates: list[str]) -> None:
        if not candidates:
            return
        if any(not is_supported_image_path(path) for path in candidates):
            unsupported = next(
                path for path in candidates if not is_supported_image_path(path)
            )
            result = inspect_image_for_list(unsupported)
            message = (
                result.message
                if isinstance(result, AddBatchRejection)
                else "仅支持 PNG、JPG/JPEG"
            )
            show_tip(self, message)
            return
        inspected: list[ImageListItemInfo] = []
        for path in candidates:
            result = inspect_image_for_list(path)
            if isinstance(result, AddBatchRejection):
                show_tip(self, result.message)
                return
            inspected.append(result)
        rejection = validate_images_add_batch(existing=self._items, adding=inspected)
        if rejection is not None:
            show_tip(self, rejection.message)
            return
        self._items.extend(inspected)
        self._refresh_table(select_row=len(self._items) - 1)

    def _on_add_files(self) -> None:
        selected, _ = QFileDialog.getOpenFileNames(
            self, "选择图片文件", "", _IMAGE_FILE_FILTER
        )
        if selected:
            self._try_add_paths(selected)

    def _on_remove(self) -> None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._items):
            show_tip(self, "请先选择要移除的文件")
            return
        if not ask_confirm(self, "确定从列表中移除选中的图片？"):
            return
        del self._items[row]
        next_row = min(row, len(self._items) - 1)
        self._refresh_table(select_row=next_row)

    def _on_clear(self) -> None:
        if not self._items:
            return
        if not ask_confirm(self, "确定清空图片列表？"):
            return
        self._items = []
        self._refresh_table()

    def _move_selected(self, delta: int) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        new_row = row + delta
        if new_row < 0 or new_row >= len(self._items):
            return
        self._items[row], self._items[new_row] = self._items[new_row], self._items[row]
        self._refresh_table(select_row=new_row)

    def _on_reorder_dropped(self, from_row: int, to_row: int) -> None:
        count = len(self._items)
        if from_row < 0 or from_row >= count:
            self._refresh_table()
            return
        if to_row < 0:
            to_row = count
        if to_row == from_row:
            self._refresh_table(select_row=from_row)
            return
        item = self._items.pop(from_row)
        if to_row > from_row:
            to_row -= 1
        insert_at = max(0, min(to_row, len(self._items)))
        self._items.insert(insert_at, item)
        self._refresh_table(select_row=insert_at)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:
        paths = [
            url.toLocalFile()
            for url in event.mimeData().urls()
            if url.isLocalFile() and url.toLocalFile()
        ]
        if paths:
            self._try_add_paths(paths)
            event.acceptProposedAction()
        else:
            event.ignore()

    def _resolve_output_dir(self) -> str:
        current = self.output_row.path()
        if not current or current == self._auto_output_path:
            self._fill_auto_output()
            return self._auto_output_path
        return current

    def _output_matches_input(self, output_path: str) -> bool:
        out_key = normalize_task_path(output_path)
        if not out_key:
            return False
        return any(normalize_task_path(item.path) == out_key for item in self._items)

    def _reject_if_any_input_busy(self) -> bool:
        for item in self._items:
            if self._reject_if_input_busy(item.path):
                return True
        return False

    def _on_run(self) -> None:
        if len(self._items) < 1:
            show_tip(self, "至少需要 1 张图片才能转换")
            return

        output_dir = self._resolve_output_dir()
        if not output_dir:
            show_tip(self, "请选择输出目录")
            return
        output_path = images_to_pdf_path(output_dir)
        if self._output_matches_input(output_path):
            show_tip(self, "不可覆盖正在转换的源文件")
            return
        if Path(output_path).exists() and not ask_confirm(
            self,
            f"输出文件已存在，是否覆盖？\n{output_path}",
        ):
            return
        if self._reject_if_any_input_busy():
            return

        input_paths = [item.path for item in self._items]
        first = input_paths[0]
        queue = self._task_queue
        service = self._pdf_service

        def operation(task: TaskRecord) -> PdfOpResult:
            return service.images_to_pdf(
                input_paths,
                output_path,
                should_cancel=lambda: bool(
                    queue.store.get(task.id)
                    and queue.store.get(task.id).cancel_requested
                ),
                on_progress=lambda done, total, detail: queue.update_progress(
                    task.id, done, total, message=detail
                ),
            )

        self._enqueue(
            TaskType.IMAGES_TO_PDF,
            first,
            output_path,
            operation,
            input_paths=input_paths,
        )
