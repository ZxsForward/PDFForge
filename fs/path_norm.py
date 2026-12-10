"""Path helpers for task identity (busy-file checks)."""

from __future__ import annotations

import os
from pathlib import Path


def normalize_task_path(path: str) -> str:
    """Normalize for comparing input paths across enqueue / busy checks."""
    if not path:
        return ""
    candidate = Path(path).expanduser()
    try:
        resolved = candidate.resolve()
    except OSError:
        resolved = candidate.absolute()
    return os.path.normcase(str(resolved))
