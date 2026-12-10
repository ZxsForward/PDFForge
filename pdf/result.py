from dataclasses import dataclass
from enum import Enum


class PdfFailureCode(str, Enum):
    WRONG_PASSWORD = "wrong_password"
    CANNOT_READ = "cannot_read"
    CANNOT_WRITE = "cannot_write"
    UNSUPPORTED_OR_CORRUPT = "unsupported_or_corrupt"
    CANCELLED = "cancelled"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class PdfOpSuccess:
    message: str
    output_path: str


@dataclass(frozen=True)
class PdfOpFailure:
    code: PdfFailureCode
    message: str


PdfOpResult = PdfOpSuccess | PdfOpFailure
