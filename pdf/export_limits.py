from dataclasses import dataclass
from math import ceil

import fitz

from pdf.result import PdfFailureCode, PdfOpFailure

MAX_EDGE_PX = 65536
MAX_PIXELS = 1 << 28
DPI_LADDER = (600, 300, 144, 72)


@dataclass
class DpiSuggestion:
    ok: bool
    suggested_dpi: int | None
    message: str


def page_pixel_size(width_pt: float, height_pt: float, dpi: int) -> tuple[int, int]:
    return (
        ceil(width_pt * dpi / 72),
        ceil(height_pt * dpi / 72),
    )


def is_safe_pixmap(w: int, h: int) -> bool:
    if w >= MAX_EDGE_PX or h >= MAX_EDGE_PX:
        return False
    return (w * h) < MAX_PIXELS


def _all_pages_safe(page_sizes_pt: list[tuple[float, float]], dpi: int) -> bool:
    for width_pt, height_pt in page_sizes_pt:
        width_px, height_px = page_pixel_size(width_pt, height_pt, dpi)
        if not is_safe_pixmap(width_px, height_px):
            return False
    return True


def suggest_export_dpi(
    page_sizes_pt: list[tuple[float, float]],
    requested_dpi: int,
) -> DpiSuggestion:
    if _all_pages_safe(page_sizes_pt, requested_dpi):
        return DpiSuggestion(ok=True, suggested_dpi=requested_dpi, message="")
    for dpi in DPI_LADDER:
        if dpi >= requested_dpi:
            continue
        if _all_pages_safe(page_sizes_pt, dpi):
            return DpiSuggestion(
                ok=False,
                suggested_dpi=dpi,
                message=f"当前 DPI 会导致页面图像过大，建议改用 {dpi} DPI",
            )
    return DpiSuggestion(
        ok=False,
        suggested_dpi=None,
        message="即使使用最低 72 DPI，页面图像仍过大，无法导出",
    )


def estimate_pdf_page_sizes_pt(
    input_path: str,
    password: str | None = None,
) -> list[tuple[float, float]] | PdfOpFailure:
    doc = None
    try:
        doc = fitz.open(input_path)
        if doc.is_encrypted and doc.authenticate(password or "") == 0:
            return PdfOpFailure(
                code=PdfFailureCode.WRONG_PASSWORD,
                message="密码错误，请重试",
            )
        return [(float(page.rect.width), float(page.rect.height)) for page in doc]
    except fitz.FileNotFoundError:
        return PdfOpFailure(
            code=PdfFailureCode.CANNOT_READ,
            message="找不到 PDF 文件",
        )
    except fitz.FileDataError:
        return PdfOpFailure(
            code=PdfFailureCode.UNSUPPORTED_OR_CORRUPT,
            message="文件损坏或无法解析",
        )
    except OSError:
        return PdfOpFailure(
            code=PdfFailureCode.CANNOT_READ,
            message="无法读取 PDF 文件",
        )
    finally:
        if doc is not None:
            doc.close()
