TASK_ROW_HEIGHT = 48
TASK_PAGE_SIZE = 8


def compute_page_size(
    available_height_px: int, *, row_height_px: int = TASK_ROW_HEIGHT
) -> int:
    """Legacy height-based estimate (unused by task list; kept for callers/tests)."""
    rows = available_height_px // row_height_px
    return max(5, min(20, rows))
