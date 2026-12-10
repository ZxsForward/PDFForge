from __future__ import annotations

import sys
from pathlib import Path


def project_root() -> Path:
    """Repo root in source runs; PyInstaller extract dir when frozen."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    # app/paths.py -> parents[0]=app, [1]=repo root
    return Path(__file__).resolve().parents[1]


def asset_path(*parts: str) -> Path:
    return project_root().joinpath(*parts)
