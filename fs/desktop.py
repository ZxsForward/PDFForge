from __future__ import annotations

from pathlib import Path


def user_desktop_dir() -> Path:
    """Return the current user's Desktop directory (Windows-first)."""
    home = Path.home()
    for name in ("Desktop", "桌面"):
        candidate = home / name
        if candidate.is_dir():
            return candidate
    return home / "Desktop"
