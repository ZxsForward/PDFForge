"""Helpers to detect whether a PDF needs an open password."""

from __future__ import annotations

import fitz


def document_needs_open_password(doc: fitz.Document) -> bool:
    if doc.needs_pass:
        return True
    if doc.is_encrypted and doc.authenticate("") == 0:
        return True
    return False


def inspect_pdf_for_decrypt(path: str) -> str | None:
    doc = None
    try:
        doc = fitz.open(path)
        if document_needs_open_password(doc):
            return None
        return "该 PDF 未加密，无需解密"
    except fitz.FileNotFoundError:
        return "找不到 PDF 文件"
    except fitz.FileDataError:
        return "文件损坏或无法解析"
    except OSError:
        return "无法读取 PDF 文件"
    except Exception:
        return "无法读取 PDF 文件"
    finally:
        if doc is not None:
            doc.close()
