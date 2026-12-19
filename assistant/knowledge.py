"""Upload validation and indexing of KnowledgeSource files (task D8). Admin-only feature."""
from __future__ import annotations

import logging

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile

from ai.rag.extract import ExtractionError

log = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = (".pdf", ".txt")
MAX_UPLOAD_MB = 10
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024


def validate_upload(file: UploadedFile) -> None:
    """Raise ValidationError with a clear message if the file must not be indexed."""
    name = file.name.lower()
    if not name.endswith(ALLOWED_EXTENSIONS):
        raise ValidationError("Only PDF and TXT files are allowed.")
    if file.size > MAX_UPLOAD_BYTES:
        raise ValidationError(f"The file is larger than {MAX_UPLOAD_MB} MB.")
    head = file.read(2048)
    file.seek(0)
    if name.endswith(".pdf") and not head.startswith(b"%PDF-"):
        raise ValidationError("This file is not a real PDF.")
    if name.endswith(".txt") and b"\x00" in head:
        raise ValidationError("This file is not a text file.")


def run_indexer(source_id: int, file_path: str, program_id: int | None, title: str) -> dict:
    from ai.rag.indexing import index_source  # lazy: loads Gemini and pgvector code

    return index_source(source_id, file_path, program_id, title)


def run_deleter(source_id: int) -> dict:
    from ai.rag.indexing import delete_source

    return delete_source(source_id)


def index_knowledge_source(source) -> bool:
    """Index the file of a KnowledgeSource and store the result on it. Never raises."""
    try:
        result = run_indexer(source.pk, source.file.path, source.program_id, source.title)
    except (ExtractionError, ValueError) as exc:
        source.status, source.error_message = source.Status.FAILED, str(exc)
    except Exception:  # quota, network, database: shown as a generic message
        log.exception("Indexing failed for KnowledgeSource %s", source.pk)
        source.status = source.Status.FAILED
        source.error_message = "Indexing failed (embedding service or database error). Try again later."
    else:
        source.status, source.error_message = source.Status.INDEXED, ""
        source.chunk_count = result["chunks"]
    source.save(update_fields=["status", "error_message", "chunk_count"])
    return source.status == source.Status.INDEXED


def remove_knowledge_source_data(source) -> None:
    """Delete the chunks and the file of a source. Never raises: a deletion must not be blocked."""
    try:
        run_deleter(source.pk)
    except Exception:
        log.exception("Could not delete chunks of KnowledgeSource %s", source.pk)
    if source.file:
        source.file.delete(save=False)
