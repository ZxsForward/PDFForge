from collections.abc import Callable

from fs.output_naming import ImageExportFormat
from pdf.export_limits import estimate_pdf_page_sizes_pt, suggest_export_dpi
from pdf.result import PdfFailureCode, PdfOpFailure, PdfOpResult


def run_page_export_with_preflight(
    *,
    input_path: str,
    output_dir: str,
    fmt: ImageExportFormat,
    dpi: int,
    password: str | None,
    export_pages: Callable[..., PdfOpResult],
    confirm_suggested_dpi: Callable[[int], bool],
    estimate_sizes: Callable[..., list[tuple[float, float]] | PdfOpFailure] | None = None,
    should_cancel: Callable[[], bool] | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> PdfOpResult:
    """Run DPI preflight then export. Safe to call from a worker thread.

    ``confirm_suggested_dpi`` must be safe to call from the worker (e.g. marshal
    to the UI thread). Preflight itself must not run on the UI thread.
    """
    if should_cancel and should_cancel():
        return PdfOpFailure(code=PdfFailureCode.CANCELLED, message="已取消")

    estimator = estimate_sizes if estimate_sizes is not None else estimate_pdf_page_sizes_pt
    sizes = estimator(input_path, password)
    if isinstance(sizes, PdfOpFailure):
        return sizes

    if should_cancel and should_cancel():
        return PdfOpFailure(code=PdfFailureCode.CANCELLED, message="已取消")

    suggestion = suggest_export_dpi(sizes, dpi)
    if not suggestion.ok and suggestion.suggested_dpi is None:
        return PdfOpFailure(code=PdfFailureCode.UNKNOWN, message=suggestion.message)

    export_dpi = dpi
    if not suggestion.ok:
        assert suggestion.suggested_dpi is not None
        if should_cancel and should_cancel():
            return PdfOpFailure(code=PdfFailureCode.CANCELLED, message="已取消")
        if not confirm_suggested_dpi(suggestion.suggested_dpi):
            return PdfOpFailure(code=PdfFailureCode.CANCELLED, message="已取消")
        export_dpi = suggestion.suggested_dpi

    if should_cancel and should_cancel():
        return PdfOpFailure(code=PdfFailureCode.CANCELLED, message="已取消")

    return export_pages(
        input_path,
        output_dir,
        fmt,
        export_dpi,
        password,
        should_cancel=should_cancel,
        on_progress=on_progress,
    )
