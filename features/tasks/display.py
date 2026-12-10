from __future__ import annotations

from datetime import datetime
from pathlib import Path

from jobs.models import TaskRecord

_PLACEHOLDER = "—"
_CLOCK_FORMAT = "%Y-%m-%d %H:%M:%S"


def format_task_duration(seconds: float | None) -> str:
    if seconds is None or seconds <= 0:
        return _PLACEHOLDER
    if seconds < 1:
        ms = max(1, round(seconds * 1000))
        return f"{ms}ms"
    rounded = round(seconds, 1)
    if rounded == int(rounded):
        return f"{int(rounded)}s"
    return f"{rounded:.1f}s"


def format_enqueue_time(created_at: float) -> str:
    return datetime.fromtimestamp(created_at).strftime(_CLOCK_FORMAT)


def format_list_enqueue_time(created_at: float) -> str:
    """List-column layout: date and time on separate lines to avoid elision."""
    return datetime.fromtimestamp(created_at).strftime("%Y-%m-%d\n%H:%M:%S")


def format_clock_time(ts: float | None) -> str:
    if ts is None:
        return _PLACEHOLDER
    return format_enqueue_time(ts)


def short_path_label(path: str) -> str:
    if not path:
        return ""
    name = Path(path).name
    return name if name else path


def short_input_label(task: TaskRecord) -> str:
    paths = task.effective_input_paths()
    if not paths:
        return _PLACEHOLDER
    return "\n".join(short_path_label(path) for path in paths)


def input_tooltip(task: TaskRecord) -> str:
    paths = task.effective_input_paths()
    if not paths:
        return ""
    return "\n".join(paths)
