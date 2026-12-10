from collections.abc import Callable
from io import BytesIO
from multiprocessing import get_context
from pathlib import Path
from queue import Empty

import fitz
from PIL import Image, ImageOps
from PIL.ExifTags import Base as ExifBase

from fs.io_prepare import (
    commit_output_file,
    make_output_temp_path,
    prepare_output_dir,
    prepare_output_file,
)
from fs.output_naming import (
    ImageExportFormat,
    embedded_image_path,
    split_page_pdf_path,
    split_range_pdf_path,
)
from pdf.images_to_pdf_limits import format_images_to_pdf_progress
from pdf.merge_limits import MERGE_PAGE_BATCH_SIZE, format_merge_progress
from pdf.page_export_process import export_pages_process_main
from pdf.result import PdfFailureCode, PdfOpFailure, PdfOpResult, PdfOpSuccess
from pdf.split_limits import (
    format_split_progress,
    iter_every_n_ranges,
    validate_ranges,
)
from pdf.split_mode import SplitMode
from pdf.watermark_limits import (
    WATERMARK_COLOR_RGB,
    WATERMARK_FILL_OPACITY,
    WATERMARK_ROTATE_DEG,
    format_watermark_progress,
    watermark_font_size,
)


def _success(message: str, output_path: str, *, overwritten: bool) -> PdfOpSuccess:
    if overwritten:
        message = f"{message}（已覆盖已有文件）"
    return PdfOpSuccess(message=message, output_path=output_path)


def _save_pdf_atomic(doc: fitz.Document, output_path: str, **save_kwargs) -> PdfOpResult | None:
    prep = prepare_output_file(output_path)
    if prep is not None:
        return prep
    temp_path = make_output_temp_path(output_path)
    try:
        doc.save(temp_path, **save_kwargs)
    except Exception:
        Path(temp_path).unlink(missing_ok=True)
        raise
    return commit_output_file(temp_path, output_path)


def _result_from_payload(payload: dict) -> PdfOpResult:
    if payload.get("ok"):
        return PdfOpSuccess(
            message=str(payload.get("message") or "导出成功"),
            output_path=str(payload.get("output_path") or ""),
        )
    code_raw = str(payload.get("code") or PdfFailureCode.UNKNOWN.value)
    try:
        code = PdfFailureCode(code_raw)
    except ValueError:
        code = PdfFailureCode.UNKNOWN
    return PdfOpFailure(
        code=code,
        message=str(payload.get("message") or "操作失败"),
    )


class PyMuPdfService:
    def encrypt(
        self,
        input_path: str,
        output_path: str,
        password: str,
    ) -> PdfOpResult:
        doc = None
        overwritten = Path(output_path).exists()
        try:
            doc = fitz.open(input_path)
            if doc.is_encrypted and doc.authenticate(password) == 0:
                return PdfOpFailure(
                    code=PdfFailureCode.WRONG_PASSWORD,
                    message="密码错误，请重试",
                )
            commit = _save_pdf_atomic(
                doc,
                output_path,
                encryption=fitz.PDF_ENCRYPT_AES_256,
                user_pw=password,
                owner_pw=password,
            )
            if commit is not None:
                return commit
            return _success("加密成功", output_path, overwritten=overwritten)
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
        except Exception:
            return PdfOpFailure(
                code=PdfFailureCode.CANNOT_WRITE,
                message="无法写入加密 PDF",
            )
        finally:
            if doc is not None:
                doc.close()

    def decrypt(
        self,
        input_path: str,
        output_path: str,
        password: str,
    ) -> PdfOpResult:
        doc = None
        overwritten = Path(output_path).exists()
        try:
            doc = fitz.open(input_path)
            if doc.is_encrypted and doc.authenticate(password) == 0:
                return PdfOpFailure(
                    code=PdfFailureCode.WRONG_PASSWORD,
                    message="密码错误，请重试",
                )
            commit = _save_pdf_atomic(
                doc, output_path, encryption=fitz.PDF_ENCRYPT_NONE
            )
            if commit is not None:
                return commit
            return _success("解密成功", output_path, overwritten=overwritten)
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
        except Exception:
            return PdfOpFailure(
                code=PdfFailureCode.CANNOT_WRITE,
                message="无法写入解密 PDF",
            )
        finally:
            if doc is not None:
                doc.close()

    def export_pages_as_images(
        self,
        input_path: str,
        output_dir: str,
        fmt: ImageExportFormat,
        dpi: int,
        password: str | None = None,
        *,
        should_cancel: Callable[[], bool] | None = None,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> PdfOpResult:
        prep = prepare_output_dir(output_dir)
        if prep is not None:
            return prep

        if should_cancel and should_cancel():
            return PdfOpFailure(
                code=PdfFailureCode.CANCELLED,
                message="已取消，已导出 0 页",
            )

        fmt_value = fmt.value if isinstance(fmt, ImageExportFormat) else str(fmt)
        ctx = get_context("spawn")
        progress_queue = ctx.Queue()
        command_queue = ctx.Queue()
        cancel_event = ctx.Event()
        proc = ctx.Process(
            target=export_pages_process_main,
            args=(
                input_path,
                output_dir,
                fmt_value,
                int(dpi),
                password,
                progress_queue,
                command_queue,
                cancel_event,
            ),
        )
        proc.start()
        payload: dict | None = None
        try:
            while True:
                if should_cancel and should_cancel():
                    cancel_event.set()
                try:
                    message = progress_queue.get(timeout=0.05)
                except Empty:
                    if not proc.is_alive():
                        break
                    continue

                kind = message[0]
                if kind == "progress":
                    done, total = int(message[1]), int(message[2])
                    if on_progress:
                        on_progress(done, total)
                    if should_cancel and should_cancel():
                        cancel_event.set()
                        command_queue.put("cancel")
                    else:
                        command_queue.put("continue")
                elif kind == "result":
                    payload = message[1]
                    break
        finally:
            if proc.is_alive():
                cancel_event.set()
                try:
                    command_queue.put("cancel")
                except Exception:
                    pass
                proc.join(timeout=5)
            if proc.is_alive():
                proc.terminate()
                proc.join(timeout=5)
            proc.close()

        if payload is None:
            return PdfOpFailure(
                code=PdfFailureCode.UNKNOWN,
                message="导出进程异常退出",
            )
        return _result_from_payload(payload)

    def extract_embedded_images(
        self,
        input_path: str,
        output_dir: str,
        password: str | None = None,
        *,
        should_cancel: Callable[[], bool] | None = None,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> PdfOpResult:
        prep = prepare_output_dir(output_dir)
        if prep is not None:
            return prep

        if should_cancel and should_cancel():
            return PdfOpFailure(
                code=PdfFailureCode.CANCELLED,
                message="已取消，已导出 0 张",
            )

        doc = None
        try:
            doc = fitz.open(input_path)
            if doc.is_encrypted and doc.authenticate(password or "") == 0:
                return PdfOpFailure(
                    code=PdfFailureCode.WRONG_PASSWORD,
                    message="密码错误，请重试",
                )

            soft_masks: set[int] = set()
            ordered: list[int] = []
            seen: set[int] = set()
            for page in doc:
                images = page.get_images()
                for item in images:
                    smask = int(item[1])
                    if smask > 0:
                        soft_masks.add(smask)
                for item in images:
                    xref = int(item[0])
                    if xref in soft_masks or xref in seen:
                        continue
                    seen.add(xref)
                    ordered.append(xref)
            ordered = [x for x in ordered if x not in soft_masks]

            total = len(ordered)
            if total == 0:
                return PdfOpSuccess(
                    message="未找到可抽取的嵌入图片",
                    output_path=output_dir,
                )

            done = 0
            skipped = 0
            for index_1based, xref in enumerate(ordered, start=1):
                if should_cancel and should_cancel():
                    return PdfOpFailure(
                        code=PdfFailureCode.CANCELLED,
                        message=f"已取消，已导出 {done} 张",
                    )

                image_bytes, ext = _extract_embedded_image_bytes(doc, xref)
                if image_bytes is None:
                    skipped += 1
                    continue

                image_path = embedded_image_path(
                    input_path,
                    output_dir,
                    index_1based=index_1based,
                    total=total,
                    ext=ext,
                )
                target = Path(image_path)
                if target.exists():
                    try:
                        target.unlink()
                    except OSError:
                        return PdfOpFailure(
                            code=PdfFailureCode.CANNOT_WRITE,
                            message=(
                                f"图片已存在且无法覆盖：{target.name}"
                                "（可能正被占用），请关闭后重试"
                            ),
                        )
                try:
                    target.write_bytes(image_bytes)
                except OSError:
                    return PdfOpFailure(
                        code=PdfFailureCode.CANNOT_WRITE,
                        message=f"无法写入图片：{target.name}",
                    )

                done += 1
                if on_progress:
                    on_progress(done, total)

            if done == 0:
                return PdfOpFailure(
                    code=PdfFailureCode.UNKNOWN,
                    message="未能抽取任何嵌入图片",
                )

            message = f"已导出 {done} 张图片"
            if skipped > 0:
                message = f"{message}（跳过 {skipped} 张）"
            return PdfOpSuccess(message=message, output_path=output_dir)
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
        except Exception:
            return PdfOpFailure(
                code=PdfFailureCode.UNKNOWN,
                message="抽取嵌入图片失败",
            )
        finally:
            if doc is not None:
                doc.close()

    def merge(
        self,
        input_paths: list[str],
        output_path: str,
        *,
        should_cancel: Callable[[], bool] | None = None,
        on_progress: Callable[[int, int, str], None] | None = None,
    ) -> PdfOpResult:
        if len(input_paths) < 2:
            return PdfOpFailure(
                code=PdfFailureCode.UNSUPPORTED_OR_CORRUPT,
                message="至少需要 2 个 PDF",
            )

        if should_cancel and should_cancel():
            return PdfOpFailure(
                code=PdfFailureCode.CANCELLED,
                message="已取消合并",
            )

        dest = None
        try:
            page_counts: list[int] = []
            for path in input_paths:
                src = fitz.open(path)
                try:
                    if _pdf_is_encrypted(src):
                        name = Path(path).name
                        return PdfOpFailure(
                            code=PdfFailureCode.UNSUPPORTED_OR_CORRUPT,
                            message=f"{name} 为加密 PDF，请先解密后再合并",
                        )
                    page_counts.append(src.page_count)
                finally:
                    src.close()

            total_pages = sum(page_counts)
            file_count = len(input_paths)
            dest = fitz.open()
            total_done = 0

            for file_index, (path, page_count) in enumerate(
                zip(input_paths, page_counts, strict=True),
                start=1,
            ):
                src = fitz.open(path)
                try:
                    for start in range(0, page_count, MERGE_PAGE_BATCH_SIZE):
                        if should_cancel and should_cancel():
                            return PdfOpFailure(
                                code=PdfFailureCode.CANCELLED,
                                message="已取消合并",
                            )
                        to_page = min(start + MERGE_PAGE_BATCH_SIZE, page_count) - 1
                        dest.insert_pdf(src, from_page=start, to_page=to_page)
                        batch_pages = to_page - start + 1
                        total_done += batch_pages
                        if on_progress:
                            on_progress(
                                total_done,
                                total_pages,
                                format_merge_progress(
                                    file_index_1based=file_index,
                                    file_count=file_count,
                                    file_page_done=start + batch_pages,
                                    file_page_total=page_count,
                                    total_done=total_done,
                                    total_pages=total_pages,
                                ),
                            )
                finally:
                    src.close()

            if should_cancel and should_cancel():
                return PdfOpFailure(
                    code=PdfFailureCode.CANCELLED,
                    message="已取消合并",
                )

            overwritten = Path(output_path).exists()
            commit = _save_pdf_atomic(dest, output_path)
            if commit is not None:
                return commit
            return _success(
                f"已合并 {file_count} 个文件，共 {total_pages} 页",
                output_path,
                overwritten=overwritten,
            )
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
        except Exception:
            return PdfOpFailure(
                code=PdfFailureCode.UNKNOWN,
                message="合并 PDF 失败",
            )
        finally:
            if dest is not None:
                dest.close()

    def split(
        self,
        input_path: str,
        output_dir: str,
        mode: SplitMode | str,
        *,
        every_n: int | None = None,
        ranges: list[tuple[int, int]] | None = None,
        should_cancel: Callable[[], bool] | None = None,
        on_progress: Callable[[int, int, str], None] | None = None,
    ) -> PdfOpResult:
        prep = prepare_output_dir(output_dir)
        if prep is not None:
            return prep

        src = None
        try:
            src = fitz.open(input_path)
            if _pdf_is_encrypted(src):
                name = Path(input_path).name
                return PdfOpFailure(
                    code=PdfFailureCode.UNSUPPORTED_OR_CORRUPT,
                    message=f"{name} 为加密 PDF，请先解密后再拆分",
                )

            try:
                split_mode = (
                    mode if isinstance(mode, SplitMode) else SplitMode(str(mode))
                )
            except ValueError:
                return PdfOpFailure(
                    code=PdfFailureCode.UNSUPPORTED_OR_CORRUPT,
                    message="不支持的拆分方式",
                )

            total_pages = src.page_count
            use_page_name = False
            if split_mode is SplitMode.EVERY_PAGE:
                units = [(index, index) for index in range(1, total_pages + 1)]
                use_page_name = True
            elif split_mode is SplitMode.EVERY_N:
                if every_n is None or every_n < 1:
                    return PdfOpFailure(
                        code=PdfFailureCode.UNSUPPORTED_OR_CORRUPT,
                        message="每 N 页的 N 必须为正整数",
                    )
                units = iter_every_n_ranges(total_pages, every_n)
            elif split_mode is SplitMode.RANGES:
                if ranges is None:
                    return PdfOpFailure(
                        code=PdfFailureCode.UNSUPPORTED_OR_CORRUPT,
                        message="请指定页码区间",
                    )
                range_error = validate_ranges(ranges, total_pages)
                if range_error is not None:
                    return PdfOpFailure(
                        code=PdfFailureCode.UNSUPPORTED_OR_CORRUPT,
                        message=range_error,
                    )
                units = list(ranges)
            else:
                return PdfOpFailure(
                    code=PdfFailureCode.UNSUPPORTED_OR_CORRUPT,
                    message="不支持的拆分方式",
                )

            total = len(units)
            done = 0
            for start, end in units:
                if should_cancel and should_cancel():
                    return PdfOpFailure(
                        code=PdfFailureCode.CANCELLED,
                        message=f"已取消，已写出 {done} 个文件",
                    )

                if use_page_name:
                    output_path = split_page_pdf_path(
                        input_path,
                        output_dir,
                        page_index_1based=start,
                        total_pages=total_pages,
                    )
                else:
                    output_path = split_range_pdf_path(
                        input_path,
                        output_dir,
                        start_1based=start,
                        end_1based=end,
                        total_pages=total_pages,
                    )

                file_prep = prepare_output_file(output_path)
                if file_prep is not None:
                    return file_prep

                temp_path = make_output_temp_path(output_path)
                dest = fitz.open()
                try:
                    dest.insert_pdf(src, from_page=start - 1, to_page=end - 1)
                    try:
                        dest.save(temp_path)
                    except OSError:
                        Path(temp_path).unlink(missing_ok=True)
                        return PdfOpFailure(
                            code=PdfFailureCode.CANNOT_WRITE,
                            message=f"无法写入 PDF：{Path(output_path).name}",
                        )
                finally:
                    dest.close()

                commit = commit_output_file(temp_path, output_path)
                if commit is not None:
                    return commit

                done += 1
                if on_progress:
                    on_progress(
                        done,
                        total,
                        format_split_progress(done=done, total=total),
                    )

            return PdfOpSuccess(
                message=f"已写出 {done} 个文件",
                output_path=output_dir,
            )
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
        except Exception:
            return PdfOpFailure(
                code=PdfFailureCode.UNKNOWN,
                message="拆分 PDF 失败",
            )
        finally:
            if src is not None:
                src.close()

    def add_watermark(
        self,
        input_path: str,
        output_path: str,
        text: str,
        *,
        password: str | None = None,
        should_cancel: Callable[[], bool] | None = None,
        on_progress: Callable[[int, int, str], None] | None = None,
    ) -> PdfOpResult:
        watermark = text.strip()
        if not watermark:
            return PdfOpFailure(
                code=PdfFailureCode.UNSUPPORTED_OR_CORRUPT,
                message="请输入水印文字",
            )

        doc = None
        try:
            doc = fitz.open(input_path)
            if doc.is_encrypted and doc.authenticate(password or "") == 0:
                return PdfOpFailure(
                    code=PdfFailureCode.WRONG_PASSWORD,
                    message="密码错误，请重试",
                )

            total = doc.page_count
            for index in range(total):
                if should_cancel and should_cancel():
                    return PdfOpFailure(
                        code=PdfFailureCode.CANCELLED,
                        message="已取消加水印",
                    )
                _insert_page_watermark(doc[index], watermark)
                done = index + 1
                if on_progress:
                    on_progress(
                        done,
                        total,
                        format_watermark_progress(done=done, total=total),
                    )

            if should_cancel and should_cancel():
                return PdfOpFailure(
                    code=PdfFailureCode.CANCELLED,
                    message="已取消加水印",
                )

            overwritten = Path(output_path).exists()
            commit = _save_pdf_atomic(
                doc, output_path, encryption=fitz.PDF_ENCRYPT_NONE
            )
            if commit is not None:
                return commit
            return _success("加水印成功", output_path, overwritten=overwritten)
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
        except Exception:
            return PdfOpFailure(
                code=PdfFailureCode.UNKNOWN,
                message="加水印失败",
            )
        finally:
            if doc is not None:
                doc.close()

    def images_to_pdf(
        self,
        image_paths: list[str],
        output_path: str,
        *,
        should_cancel: Callable[[], bool] | None = None,
        on_progress: Callable[[int, int, str], None] | None = None,
    ) -> PdfOpResult:
        if not image_paths:
            return PdfOpFailure(
                code=PdfFailureCode.UNSUPPORTED_OR_CORRUPT,
                message="请先添加图片",
            )

        doc = None
        try:
            doc = fitz.open()
            total = len(image_paths)
            for index, path in enumerate(image_paths):
                if should_cancel and should_cancel():
                    return PdfOpFailure(
                        code=PdfFailureCode.CANCELLED,
                        message="已取消按图出页",
                    )
                try:
                    width, height, stream = _prepare_image_for_pdf(path)
                    page = doc.new_page(width=float(width), height=float(height))
                    page.insert_image(page.rect, stream=stream)
                except Exception:
                    name = Path(path).name
                    return PdfOpFailure(
                        code=PdfFailureCode.UNSUPPORTED_OR_CORRUPT,
                        message=f"无法处理 {name}，文件可能已损坏",
                    )
                done = index + 1
                if on_progress:
                    on_progress(
                        done,
                        total,
                        format_images_to_pdf_progress(done=done, total=total),
                    )

            if should_cancel and should_cancel():
                return PdfOpFailure(
                    code=PdfFailureCode.CANCELLED,
                    message="已取消按图出页",
                )

            overwritten = Path(output_path).exists()
            commit = _save_pdf_atomic(doc, output_path)
            if commit is not None:
                return commit
            return _success(
                f"已合成 {total} 张图片",
                output_path,
                overwritten=overwritten,
            )
        except OSError:
            return PdfOpFailure(
                code=PdfFailureCode.CANNOT_WRITE,
                message="无法写入 PDF",
            )
        except Exception:
            return PdfOpFailure(
                code=PdfFailureCode.UNKNOWN,
                message="按图出页失败",
            )
        finally:
            if doc is not None:
                doc.close()


def _exif_orientation_changes_pixels(image: Image.Image) -> bool:
    orientation = image.getexif().get(ExifBase.Orientation, 1)
    return orientation in {2, 3, 4, 5, 6, 7, 8}


def _encode_oriented_image(image: Image.Image) -> bytes:
    buffer = BytesIO()
    to_save = image
    if image.mode not in {"RGB", "RGBA", "L", "LA", "P", "1"}:
        to_save = image.convert("RGB")
    to_save.save(buffer, format="PNG")
    return buffer.getvalue()


def _prepare_image_for_pdf(path: str) -> tuple[int, int, bytes]:
    with Image.open(path) as image:
        image.load()
        pixels_changed = _exif_orientation_changes_pixels(image)
        oriented = ImageOps.exif_transpose(image)
        width, height = oriented.size
        if pixels_changed:
            stream = _encode_oriented_image(oriented)
        else:
            stream = Path(path).read_bytes()
        return width, height, stream


def _insert_page_watermark(page: fitz.Page, text: str) -> None:
    fontsize = watermark_font_size(page.rect.width)
    page_rect = page.rect
    pivot = fitz.Point(
        (page_rect.x0 + page_rect.x1) / 2.0,
        (page_rect.y0 + page_rect.y1) / 2.0,
    )
    # insert_textbox only accepts rotate 0/90/180/270; apply ±45 via morph.
    morph = (pivot, fitz.Matrix(WATERMARK_ROTATE_DEG))

    def draw(size: float) -> tuple[fitz.Shape, float]:
        # china-s line box is ~1.58*fontsize; 2.0 holds one line (or a short wrap).
        box_height = size * 2.0
        box = fitz.Rect(
            page_rect.x0,
            pivot.y - box_height / 2.0,
            page_rect.x1,
            pivot.y + box_height / 2.0,
        )
        shape = page.new_shape()
        remaining = shape.insert_textbox(
            box,
            text,
            fontsize=size,
            fontname="china-s",
            color=WATERMARK_COLOR_RGB,
            fill_opacity=WATERMARK_FILL_OPACITY,
            align=fitz.TEXT_ALIGN_CENTER,
            morph=morph,
        )
        return shape, remaining

    shape, remaining = draw(fontsize)
    if remaining < 0:
        shape, remaining = draw(max(28.0, fontsize * 0.8))
    shape.commit(overlay=True)


def _pdf_is_encrypted(doc: fitz.Document) -> bool:
    if doc.needs_pass:
        return True
    if doc.is_encrypted and doc.authenticate("") == 0:
        return True
    return False


def _pixmap_png_bytes(doc: fitz.Document, xref: int) -> bytes | None:
    pix = None
    try:
        pix = fitz.Pixmap(doc, xref)
        if pix.n - pix.alpha >= 4:  # CMYK or similar
            pix = fitz.Pixmap(fitz.csRGB, pix)
        return pix.tobytes("png")
    except Exception:
        return None
    finally:
        pix = None


def _extract_embedded_image_bytes(
    doc: fitz.Document,
    xref: int,
) -> tuple[bytes | None, str]:
    try:
        info = doc.extract_image(xref)
    except Exception:
        return None, ""

    if not info or not info.get("image"):
        return None, ""

    raw_ext = str(info.get("ext") or "").strip().lstrip(".").lower()
    if raw_ext:
        return bytes(info["image"]), raw_ext

    png_bytes = _pixmap_png_bytes(doc, xref)
    if png_bytes is None:
        return None, ""
    return png_bytes, "png"
