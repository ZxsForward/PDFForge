from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image

IMAGES_TO_PDF_MAX_FILES = 50
IMAGES_TO_PDF_MAX_TOTAL_BYTES = 500 * 1024**2
IMAGES_TO_PDF_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg"})


@dataclass(frozen=True)
class ImageListItemInfo:
    path: str
    size_bytes: int


@dataclass(frozen=True)
class AddBatchRejection:
    message: str


def format_images_to_pdf_progress(*, done: int, total: int) -> str:
    return f"图片 {done}/{total}"


def is_supported_image_path(path: str) -> bool:
    return Path(path).suffix.lower() in IMAGES_TO_PDF_EXTENSIONS


def inspect_image_for_list(path: str) -> ImageListItemInfo | AddBatchRejection:
    file_path = Path(path)
    name = file_path.name

    if not is_supported_image_path(path):
        return AddBatchRejection(
            message=f"{name} 不是支持的图片格式（仅 PNG、JPG/JPEG）",
        )

    try:
        size_bytes = file_path.stat().st_size
    except OSError:
        return AddBatchRejection(message=f"无法读取 {name} 的文件大小")

    try:
        with Image.open(path) as image:
            image.verify()
    except Exception:
        return AddBatchRejection(message=f"无法读取 {name}，文件可能已损坏")

    return ImageListItemInfo(path=path, size_bytes=size_bytes)


def validate_images_add_batch(
    existing: list[ImageListItemInfo],
    adding: list[ImageListItemInfo],
) -> AddBatchRejection | None:
    total_files = len(existing) + len(adding)
    if total_files > IMAGES_TO_PDF_MAX_FILES:
        return AddBatchRejection(message="超出上限：最多 50 张图片")

    total_bytes = sum(item.size_bytes for item in existing) + sum(
        item.size_bytes for item in adding
    )
    if total_bytes > IMAGES_TO_PDF_MAX_TOTAL_BYTES:
        return AddBatchRejection(message="超出上限：合计体积不能超过 500MB")

    return None
