from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import fitz

MERGE_MAX_FILES = 20
MERGE_MAX_TOTAL_PAGES = 3000
MERGE_MAX_TOTAL_BYTES = 1610612736
MERGE_PAGE_BATCH_SIZE = 100

_SIZE_UNITS = ("B", "KB", "MB", "GB")


@dataclass(frozen=True)
class PdfListItemInfo:
    path: str
    page_count: int
    size_bytes: int


@dataclass(frozen=True)
class AddBatchRejection:
    message: str


def format_file_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"

    value = float(num_bytes)
    unit_index = 0
    while value >= 1024 and unit_index < len(_SIZE_UNITS) - 1:
        value /= 1024
        unit_index += 1

    if value == int(value):
        return f"{int(value)} {_SIZE_UNITS[unit_index]}"

    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return f"{text} {_SIZE_UNITS[unit_index]}"


def format_merge_progress(
    *,
    file_index_1based: int,
    file_count: int,
    file_page_done: int,
    file_page_total: int,
    total_done: int,
    total_pages: int,
) -> str:
    return (
        f"文件 {file_index_1based}/{file_count}，"
        f"本文件 {file_page_done}/{file_page_total} 页；"
        f"总计 {total_done}/{total_pages} 页"
    )


def _is_encrypted_pdf(doc: fitz.Document) -> bool:
    if doc.needs_pass:
        return True
    if doc.is_encrypted and doc.authenticate("") == 0:
        return True
    return False


def inspect_pdf_for_merge(path: str) -> PdfListItemInfo | AddBatchRejection:
    file_path = Path(path)
    name = file_path.name

    if file_path.suffix.lower() != ".pdf":
        return AddBatchRejection(message=f"{name} 不是 PDF 文件")

    doc = None
    try:
        doc = fitz.open(path)
        if _is_encrypted_pdf(doc):
            return AddBatchRejection(
                message=f"{name} 为加密 PDF，请先解密后再添加",
            )
        page_count = doc.page_count
    except Exception:
        return AddBatchRejection(message=f"无法打开或读取 {name}，文件可能已损坏")
    finally:
        if doc is not None:
            doc.close()

    try:
        size_bytes = file_path.stat().st_size
    except OSError:
        return AddBatchRejection(message=f"无法读取 {name} 的文件大小")

    return PdfListItemInfo(path=path, page_count=page_count, size_bytes=size_bytes)


def would_exceed_limits(
    existing: list[PdfListItemInfo],
    adding: list[PdfListItemInfo],
) -> str | None:
    total_files = len(existing) + len(adding)
    if total_files > MERGE_MAX_FILES:
        return (
            f"合并列表最多 {MERGE_MAX_FILES} 个文件，"
            f"当前已有 {len(existing)} 个，再添加 {len(adding)} 个将超出上限"
        )

    total_pages = sum(item.page_count for item in existing) + sum(
        item.page_count for item in adding
    )
    if total_pages > MERGE_MAX_TOTAL_PAGES:
        return (
            f"合并总页数不能超过 {MERGE_MAX_TOTAL_PAGES} 页，"
            f"当前合计 {total_pages} 页"
        )

    total_bytes = sum(item.size_bytes for item in existing) + sum(
        item.size_bytes for item in adding
    )
    if total_bytes > MERGE_MAX_TOTAL_BYTES:
        return (
            f"合并总体积不能超过 {format_file_size(MERGE_MAX_TOTAL_BYTES)}，"
            f"当前合计 {format_file_size(total_bytes)}"
        )

    return None


def validate_add_batch(
    *,
    existing: list[PdfListItemInfo],
    candidates: list[str],
) -> list[PdfListItemInfo] | AddBatchRejection:
    inspected: list[PdfListItemInfo] = []
    for candidate in candidates:
        result = inspect_pdf_for_merge(candidate)
        if isinstance(result, AddBatchRejection):
            return result
        inspected.append(result)

    limit_reason = would_exceed_limits(existing, inspected)
    if limit_reason is not None:
        return AddBatchRejection(message=limit_reason)

    return inspected
