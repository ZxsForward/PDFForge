from collections.abc import Callable
from typing import Protocol

from fs.output_naming import ImageExportFormat
from pdf.result import PdfOpResult
from pdf.split_mode import SplitMode


class PdfService(Protocol):
    def encrypt(
        self,
        input_path: str,
        output_path: str,
        password: str,
    ) -> PdfOpResult: ...

    def decrypt(
        self,
        input_path: str,
        output_path: str,
        password: str,
    ) -> PdfOpResult: ...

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
    ) -> PdfOpResult: ...

    def extract_embedded_images(
        self,
        input_path: str,
        output_dir: str,
        password: str | None = None,
        *,
        should_cancel: Callable[[], bool] | None = None,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> PdfOpResult: ...

    def merge(
        self,
        input_paths: list[str],
        output_path: str,
        *,
        should_cancel: Callable[[], bool] | None = None,
        on_progress: Callable[[int, int, str], None] | None = None,
    ) -> PdfOpResult: ...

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
    ) -> PdfOpResult: ...

    def add_watermark(
        self,
        input_path: str,
        output_path: str,
        text: str,
        *,
        password: str | None = None,
        should_cancel: Callable[[], bool] | None = None,
        on_progress: Callable[[int, int, str], None] | None = None,
    ) -> PdfOpResult: ...

    def images_to_pdf(
        self,
        image_paths: list[str],
        output_path: str,
        *,
        should_cancel: Callable[[], bool] | None = None,
        on_progress: Callable[[int, int, str], None] | None = None,
    ) -> PdfOpResult: ...
