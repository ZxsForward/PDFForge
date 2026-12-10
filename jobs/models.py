from dataclasses import dataclass
from enum import Enum


class TaskType(str, Enum):
    ENCRYPT = "encrypt"
    DECRYPT = "decrypt"
    PAGE_EXPORT = "page_export"
    IMAGE_EXTRACT = "image_extract"
    MERGE = "merge"
    SPLIT = "split"
    WATERMARK = "watermark"
    IMAGES_TO_PDF = "images_to_pdf"

    @property
    def label(self) -> str:
        return _TASK_TYPE_LABELS[self]


class TaskStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    CANCELLING = "cancelling"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


_TASK_TYPE_LABELS = {
    TaskType.ENCRYPT: "加密",
    TaskType.DECRYPT: "解密",
    TaskType.PAGE_EXPORT: "按页出图",
    TaskType.IMAGE_EXTRACT: "抽取图片",
    TaskType.MERGE: "合并",
    TaskType.SPLIT: "拆分",
    TaskType.WATERMARK: "加水印",
    TaskType.IMAGES_TO_PDF: "按图出页",
}


@dataclass
class TaskRecord:
    id: str
    type: TaskType
    status: TaskStatus
    input_path: str
    output_path: str
    created_at: float
    message: str = ""
    started_at: float | None = None
    finished_at: float | None = None
    progress_done: int | None = None
    progress_total: int | None = None
    cancel_requested: bool = False
    input_paths: tuple[str, ...] = ()
    params_summary: str = ""

    def effective_input_paths(self) -> tuple[str, ...]:
        if self.input_paths:
            return self.input_paths
        if self.input_path:
            return (self.input_path,)
        return ()
