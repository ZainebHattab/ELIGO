"""Extract text from an uploaded file as pages of {page, text}. Allowed types: PDF and TXT."""
from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

ALLOWED_EXTENSIONS = (".pdf", ".txt")


class ExtractionError(ValueError):
    """The file cannot be read. The message is safe to show to an admin."""


def _pdf_texts(path: Path) -> list[str]:
    try:
        reader = PdfReader(path)
        if reader.is_encrypted:
            raise ExtractionError("The PDF is password-protected.")
        return [(page.extract_text() or "") for page in reader.pages]
    except PyPdfError as exc:
        raise ExtractionError("The PDF is corrupt or cannot be read.") from exc


def _txt_texts(path: Path) -> list[str]:
    try:
        return [path.read_text(encoding="utf-8-sig")]
    except UnicodeDecodeError as exc:
        raise ExtractionError("The text file is not UTF-8.") from exc


def extract_pages(file_path: str | Path) -> list[dict]:
    """Return [{"page": n, "text": ...}]. Page numbers are real; pages without text are skipped."""
    path = Path(file_path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        texts = _pdf_texts(path)
    elif suffix == ".txt":
        texts = _txt_texts(path)
    else:
        raise ExtractionError(f"File type {suffix or '(none)'} is not allowed. Use PDF or TXT.")

    pages = [{"page": n, "text": t.strip()} for n, t in enumerate(texts, start=1) if t.strip()]
    if not pages:
        raise ExtractionError("No text found. A scanned PDF (images only) cannot be indexed.")
    return pages
