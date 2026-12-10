import fitz

WATERMARK_MAX_TOTAL_PAGES = 3000
DEFAULT_WATERMARK_TEXT = "内部资料"
WATERMARK_ROTATE_DEG = 45
WATERMARK_FILL_OPACITY = 0.28
WATERMARK_COLOR_RGB = (0.47, 0.47, 0.47)
WATERMARK_PASSWORD_ERROR_TIP = "密码错误，请重试"


def watermark_font_size(page_width: float) -> float:
    return max(28.0, min(96.0, page_width * 0.12))


def format_watermark_progress(*, done: int, total: int) -> str:
    return f"已处理 {done}/{total} 页"


def check_watermark_hard_limits(*, total_pages: int) -> str | None:
    if total_pages > WATERMARK_MAX_TOTAL_PAGES:
        return f"PDF 总页数不能超过 {WATERMARK_MAX_TOTAL_PAGES} 页"
    return None


def count_pdf_pages(
    path: str,
    password: str | None = None,
) -> tuple[int, None] | tuple[None, str]:
    doc = None
    try:
        doc = fitz.open(path)
        if not doc.is_pdf:
            return None, "文件损坏或无法解析"
        if doc.is_encrypted and doc.authenticate(password or "") == 0:
            return None, WATERMARK_PASSWORD_ERROR_TIP
        return doc.page_count, None
    except fitz.FileNotFoundError:
        return None, "找不到 PDF 文件"
    except fitz.FileDataError:
        return None, "文件损坏或无法解析"
    except OSError:
        return None, "无法读取 PDF 文件"
    finally:
        if doc is not None:
            doc.close()
