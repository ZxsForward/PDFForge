from datetime import datetime
from enum import Enum
from pathlib import Path


class ImageExportFormat(str, Enum):
    PNG = "png"
    JPG = "jpg"


def _output_pdf_path(input_path: str, suffix: str, output_dir: str | None) -> str:
    source = Path(input_path)
    stem = source.stem
    directory = Path(output_dir) if output_dir is not None else source.parent
    return str(directory / f"{stem}_{suffix}.pdf")


def encrypted_pdf_path(input_path: str, output_dir: str | None = None) -> str:
    return _output_pdf_path(input_path, "encrypted", output_dir)


def decrypted_pdf_path(input_path: str, output_dir: str | None = None) -> str:
    return _output_pdf_path(input_path, "decrypted", output_dir)


def watermarked_pdf_path(input_path: str, output_dir: str | None = None) -> str:
    return _output_pdf_path(input_path, "watermarked", output_dir)


def page_image_path(
    input_path: str,
    output_dir: str,
    page_index_1based: int,
    total_pages: int,
    fmt: ImageExportFormat | str,
) -> str:
    source = Path(input_path)
    pad_width = len(str(total_pages))
    page_number = str(page_index_1based).zfill(pad_width)
    # QComboBox.currentData() may return a plain str for str-Enum values.
    ext = fmt.value if isinstance(fmt, ImageExportFormat) else ImageExportFormat(fmt).value
    filename = f"{source.stem}_page_{page_number}.{ext}"
    return str(Path(output_dir) / filename)


def embedded_image_path(
    input_path: str,
    output_dir: str,
    index_1based: int,
    total: int,
    ext: str,
) -> str:
    source = Path(input_path)
    pad_width = len(str(total))
    index = str(index_1based).zfill(pad_width)
    normalized = (ext or "png").lstrip(".").lower() or "png"
    filename = f"{source.stem}_img_{index}.{normalized}"
    return str(Path(output_dir) / filename)


def merged_pdf_path(output_dir: str | Path, when: datetime | None = None) -> str:
    stamp = (when or datetime.now()).strftime("%Y%m%d_%H%M%S")
    return str(Path(output_dir) / f"merged_{stamp}.pdf")


def images_to_pdf_path(output_dir: str | Path, when: datetime | None = None) -> str:
    stamp = (when or datetime.now()).strftime("%Y%m%d_%H%M%S")
    return str(Path(output_dir) / f"img2pdf_{stamp}.pdf")


def page_pad_width(total_pages: int) -> int:
    return max(1, len(str(max(total_pages, 1))))


def split_page_pdf_path(
    input_path: str,
    output_dir: str,
    page_index_1based: int,
    total_pages: int,
) -> str:
    stem = Path(input_path).stem
    pad = page_pad_width(total_pages)
    name = f"{stem}_page_{str(page_index_1based).zfill(pad)}.pdf"
    return str(Path(output_dir) / name)


def split_range_pdf_path(
    input_path: str,
    output_dir: str,
    start_1based: int,
    end_1based: int,
    total_pages: int,
) -> str:
    stem = Path(input_path).stem
    pad = page_pad_width(total_pages)
    name = (
        f"{stem}_p{str(start_1based).zfill(pad)}"
        f"-p{str(end_1based).zfill(pad)}.pdf"
    )
    return str(Path(output_dir) / name)
