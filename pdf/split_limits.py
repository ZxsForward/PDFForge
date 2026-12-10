from __future__ import annotations

from pathlib import Path

import fitz

from pdf.split_mode import SplitMode

SPLIT_MAX_TOTAL_PAGES = 3000
SPLIT_MAX_OUTPUT_FILES = 500
SPLIT_MAX_RANGES = 10


def iter_every_n_ranges(total_pages: int, every_n: int) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    start = 1
    while start <= total_pages:
        end = min(start + every_n - 1, total_pages)
        ranges.append((start, end))
        start = end + 1
    return ranges


def expected_output_count(
    mode: SplitMode,
    *,
    total_pages: int,
    every_n: int | None = None,
    ranges: list[tuple[int, int]] | None = None,
) -> int:
    if mode is SplitMode.EVERY_PAGE:
        return total_pages
    if mode is SplitMode.EVERY_N:
        if every_n is None:
            raise ValueError("every_n is required for EVERY_N mode")
        return len(iter_every_n_ranges(total_pages, every_n))
    if mode is SplitMode.RANGES:
        if ranges is None:
            raise ValueError("ranges is required for RANGES mode")
        return len(ranges)
    raise ValueError(f"unsupported split mode: {mode}")


def validate_ranges(ranges: list[tuple[int, int]], total_pages: int) -> str | None:
    if len(ranges) > SPLIT_MAX_RANGES:
        return f"页码区间最多 {SPLIT_MAX_RANGES} 组"

    for index, (start, end) in enumerate(ranges, start=1):
        if start < 1 or end > total_pages or start > end:
            return f"第 {index} 组页码区间无效，须在 1 至 {total_pages} 之间且起始页不大于结束页"

    return None


def check_split_hard_limits(*, total_pages: int, output_count: int) -> str | None:
    if total_pages > SPLIT_MAX_TOTAL_PAGES:
        return f"PDF 总页数不能超过 {SPLIT_MAX_TOTAL_PAGES} 页"
    if output_count > SPLIT_MAX_OUTPUT_FILES:
        return f"预计输出文件数不能超过 {SPLIT_MAX_OUTPUT_FILES} 个"
    return None


def format_split_progress(*, done: int, total: int) -> str:
    return f"已写出 {done}/{total} 个文件"


def _is_encrypted_pdf(doc: fitz.Document) -> bool:
    if doc.needs_pass:
        return True
    if doc.is_encrypted and doc.authenticate("") == 0:
        return True
    return False


def inspect_pdf_for_split(path: str) -> tuple[int, None] | tuple[None, str]:
    file_path = Path(path)
    name = file_path.name

    if file_path.suffix.lower() != ".pdf":
        return None, f"{name} 不是 PDF 文件"

    doc = None
    try:
        doc = fitz.open(path)
        if _is_encrypted_pdf(doc):
            return None, f"{name} 为加密 PDF，请先解密后再拆分"
        page_count = doc.page_count
    except Exception:
        return None, f"无法打开或读取 {name}，文件可能已损坏"
    finally:
        if doc is not None:
            doc.close()

    return page_count, None
