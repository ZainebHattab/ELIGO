"""Index one uploaded source (Sprint 3, task A9, gate G5).

Same chunking and embeddings as build_index.py, so an uploaded document is searched exactly like
the prepared sources. Dependencies are injected so tests never call Gemini or need pgvector.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path

from .chunking import Chunk, chunk_document

CHUNK_SIZE, CHUNK_OVERLAP = 900, 150  # same setting as build_index.py (setting B, A6)
ALLOWED_SUFFIXES = (".pdf", ".txt", ".md")
MIN_TEXT_CHARS = 50  # below this, the file is probably a scan without a text layer

Embedder = Callable[[list[str]], list[list[float]]]
Store = Callable[[dict, list[Chunk], list[list[float]]], None]


class IndexingError(ValueError):
    """The file cannot be indexed (wrong type, no text). The message is shown to the admin."""


def source_index_id(source_id: int) -> str:
    """The source_id under which an upload's chunks are stored (KnowledgeSource.index_id)."""
    return f"upload-{source_id}"


def extract_pages(file_path: str | Path) -> list[dict]:
    """[{"page": 1, "text": "..."}]. A text file is one page."""
    path = Path(file_path)
    suffix = path.suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise IndexingError(f"Unsupported file type {suffix or '(none)'}: use {', '.join(ALLOWED_SUFFIXES)}.")
    if suffix == ".pdf":
        from pypdf import PdfReader

        try:
            reader = PdfReader(str(path))
            pages = [{"page": i + 1, "text": (p.extract_text() or "").strip()} for i, p in enumerate(reader.pages)]
        except Exception as exc:  # pypdf raises many types on a broken file
            raise IndexingError(f"The PDF could not be read: {exc}") from exc
    else:
        pages = [{"page": 1, "text": path.read_text(encoding="utf-8", errors="replace").strip()}]
    if sum(len(p["text"]) for p in pages) < MIN_TEXT_CHARS:
        raise IndexingError("No text could be extracted. A scanned PDF needs OCR before upload.")
    return pages


def build_doc(
    source_id: int, file_path: str | Path, title: str = "", url: str = "",
    scheme_slug: str = "", program_slug: str | None = None, date_checked: date | None = None,
) -> dict:
    """The same document shape as ai/data/sources/clean/*.json."""
    return {
        "id": source_index_id(source_id),
        "title": title or Path(file_path).stem.replace("_", " "),
        "url": url or "",
        "date_checked": (date_checked or date.today()).isoformat(),
        "scheme_slug": scheme_slug or "",
        "program_slugs": [program_slug.lower()] if program_slug else [],
        "cycle": "",
        "pages": extract_pages(file_path),
    }


def run_index(doc: dict, embed: Embedder | None, store: Store | None) -> dict:
    chunks = chunk_document(doc, CHUNK_SIZE, CHUNK_OVERLAP)
    if not chunks:
        raise IndexingError("The document produced no usable chunk.")
    if embed is None or store is None:  # stub mode: file checked and chunked, nothing stored
        return {"chunks": len(chunks), "stored": False}
    from .embeddings import embedding_input

    vectors = embed([embedding_input(doc["title"], c.text) for c in chunks])
    store(doc, chunks, vectors)
    return {"chunks": len(chunks), "stored": True}


def _live_embed(texts: list[str]) -> list[list[float]]:
    from .embeddings import embed_texts

    return embed_texts(texts)


def _live_store(doc: dict, chunks: list[Chunk], vectors: list[list[float]]) -> None:
    from .store import connect, ensure_schema, replace_source

    with connect() as conn:
        ensure_schema(conn)
        replace_source(conn, doc, chunks, vectors)


def remove_source(source_id: int) -> None:
    """Delete an upload's chunks (called when the admin deletes the source). No-op in stub mode."""
    from .answering import get_rag_mode

    if get_rag_mode() != "live":
        return
    from .store import connect, delete_source

    with connect() as conn:
        delete_source(conn, source_index_id(source_id))


def index_source(
    source_id: int, file_path: str, program_id: int | None = None, *,
    title: str = "", url: str = "", scheme_slug: str = "", date_checked: date | None = None,
) -> dict:
    """Extract, chunk, embed and store one uploaded file. Returns {"chunks": int, "stored": bool}.

    Re-indexing the same source_id replaces its chunks. In RAG_MODE=stub the file is checked and
    chunked but not embedded nor stored (stored=False), so the admin flow works without an API key.
    Raises IndexingError for a file that cannot be indexed.
    """
    from .answering import get_rag_mode

    program_slug = None
    if program_id is not None:
        from .programs import resolve_program

        ref = resolve_program(program_id)
        if ref is None:
            raise IndexingError(f"Unknown program id {program_id}.")
        program_slug, scheme_slug = ref.slug, ref.scheme_slug

    doc = build_doc(source_id, file_path, title, url, scheme_slug, program_slug, date_checked)
    if get_rag_mode() == "live":
        return run_index(doc, _live_embed, _live_store)
    return run_index(doc, None, None)
