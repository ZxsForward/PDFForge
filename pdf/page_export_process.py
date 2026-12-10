"""Page export job body — runs in a child process so encode/save do not hold the UI GIL."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import fitz

from fs.output_naming import ImageExportFormat, page_image_path
from pdf.result import PdfFailureCode


def _is_overly_large_image(exc: BaseException) -> bool:
    return type(exc).__name__ == "FzErrorLimit" or "Overly large" in str(exc)


def export_pages_job_body(
    *,
    input_path: str,
    output_dir: str,
    fmt_value: str,
    dpi: int,
    password: str | None,
    cancel_event: Any | None = None,
    progress_queue: Any | None = None,
    command_queue: Any | None = None,
) -> dict[str, Any]:
    """Export pages; return a pickle-friendly result dict.

    When ``progress_queue`` / ``command_queue`` are provided (multiprocess mode),
    after each page the worker sends progress and waits for ``continue`` / ``cancel``.
    """
    doc = None
    fmt = ImageExportFormat(fmt_value)
    try:
        if cancel_event is not None and cancel_event.is_set():
            return {
                "ok": False,
                "code": PdfFailureCode.CANCELLED.value,
                "message": "已取消，已导出 0 页",
            }

        doc = fitz.open(input_path)
        if doc.is_encrypted and doc.authenticate(password or "") == 0:
            return {
                "ok": False,
                "code": PdfFailureCode.WRONG_PASSWORD.value,
                "message": "密码错误，请重试",
            }

        total_pages = doc.page_count
        scale = dpi / 72
        matrix = fitz.Matrix(scale, scale)
        overwritten_any = False

        for page_index in range(total_pages):
            if cancel_event is not None and cancel_event.is_set():
                return {
                    "ok": False,
                    "code": PdfFailureCode.CANCELLED.value,
                    "message": f"已取消，已导出 {page_index} 页",
                }

            page = doc[page_index]
            pix = page.get_pixmap(matrix=matrix)
            image_path = page_image_path(
                input_path,
                output_dir,
                page_index_1based=page_index + 1,
                total_pages=total_pages,
                fmt=fmt,
            )
            target = Path(image_path)
            if target.exists():
                overwritten_any = True
                try:
                    target.unlink()
                except OSError:
                    return {
                        "ok": False,
                        "code": PdfFailureCode.CANNOT_WRITE.value,
                        "message": (
                            f"图片已存在且无法覆盖：{target.name}"
                            "（可能正被占用），请关闭后重试"
                        ),
                    }
            pix.save(image_path)
            # Drop pixmap promptly in the child process.
            del pix

            if progress_queue is not None:
                progress_queue.put(("progress", page_index + 1, total_pages))
            if command_queue is not None:
                cmd = command_queue.get()
                if cmd == "cancel":
                    return {
                        "ok": False,
                        "code": PdfFailureCode.CANCELLED.value,
                        "message": f"已取消，已导出 {page_index + 1} 页",
                    }

        message = f"已导出 {total_pages} 页"
        if overwritten_any:
            message = f"{message}（已覆盖已有文件）"
        return {
            "ok": True,
            "message": message,
            "output_path": output_dir,
        }
    except fitz.FileNotFoundError:
        return {
            "ok": False,
            "code": PdfFailureCode.CANNOT_READ.value,
            "message": "找不到 PDF 文件",
        }
    except fitz.FileDataError:
        return {
            "ok": False,
            "code": PdfFailureCode.UNSUPPORTED_OR_CORRUPT.value,
            "message": "文件损坏或无法解析",
        }
    except OSError as exc:
        return {
            "ok": False,
            "code": PdfFailureCode.CANNOT_READ.value,
            "message": f"无法读取或写入文件：{exc}",
        }
    except Exception as exc:
        if _is_overly_large_image(exc):
            return {
                "ok": False,
                "code": PdfFailureCode.UNKNOWN.value,
                "message": "页面图像过大，请降低 DPI",
            }
        return {
            "ok": False,
            "code": PdfFailureCode.CANNOT_WRITE.value,
            "message": f"无法导出页面图片：{type(exc).__name__}: {exc}",
        }
    finally:
        if doc is not None:
            doc.close()


def export_pages_process_main(
    input_path: str,
    output_dir: str,
    fmt_value: str,
    dpi: int,
    password: str | None,
    progress_queue: Any,
    command_queue: Any,
    cancel_event: Any,
) -> None:
    """Entry point for ``multiprocessing.Process`` (must stay top-level for spawn)."""
    result = export_pages_job_body(
        input_path=input_path,
        output_dir=output_dir,
        fmt_value=fmt_value,
        dpi=dpi,
        password=password,
        cancel_event=cancel_event,
        progress_queue=progress_queue,
        command_queue=command_queue,
    )
    progress_queue.put(("result", result))
