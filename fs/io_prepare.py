"""Helpers for preparing PDF output paths before write."""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from pdf.result import PdfFailureCode, PdfOpFailure, PdfOpResult


def prepare_output_file(output_path: str) -> PdfOpResult | None:
    """Ensure parent exists. Does not delete an existing target file."""
    path = Path(output_path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        return PdfOpFailure(
            code=PdfFailureCode.CANNOT_WRITE,
            message="无法创建输出目录，请检查路径权限",
        )
    return None


def make_output_temp_path(output_path: str) -> str:
    path = Path(output_path)
    token = uuid.uuid4().hex[:8]
    return str(path.parent / f"{path.stem}.pdfforge-tmp-{token}{path.suffix}")


def commit_output_file(temp_path: str, output_path: str) -> PdfOpResult | None:
    try:
        os.replace(temp_path, output_path)
    except OSError:
        try:
            Path(temp_path).unlink(missing_ok=True)
        except OSError:
            pass
        return PdfOpFailure(
            code=PdfFailureCode.CANNOT_WRITE,
            message="输出文件已存在且无法覆盖（可能正被占用），请关闭后重试或更换输出路径",
        )
    return None


def prepare_output_dir(output_dir: str) -> PdfOpResult | None:
    path = Path(output_dir)
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        return PdfOpFailure(
            code=PdfFailureCode.CANNOT_WRITE,
            message="无法创建输出目录，请检查路径权限",
        )
    if not path.is_dir():
        return PdfOpFailure(
            code=PdfFailureCode.CANNOT_WRITE,
            message="输出路径不是有效目录",
        )
    return None
