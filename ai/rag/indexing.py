"""Index an uploaded file into rag_chunk (task A9). Outside the 4 frozen ai/ signatures.

Same pipeline as build_index: chunk (never across a page), embed, replace_source.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path

from . import store
from .build_index import CHUNK_OVERLAP, CHUNK_SIZE
from .chunking import Chunk, chunk_document
from .embeddings import embed_texts, embedding_input
from .extract import ExtractionError, extract_pages
from .programs import ProgramRef, resolve_program

Embedder = Callable[[list[str]], list[list[float]]]
Resolver = Callable[[int], ProgramRef | None]
Saver = Callable[[dict, list[Chunk], list[list[float]]], None]
Deleter = Callable[[str], int]


def upload_index_id(source_id: int) -> str:
    """Same value as KnowledgeSource.index_id."""
    return f"upload-{source_id}"


def build_doc(source_id: int, title: str, pages: list[dict], program: ProgramRef | None, today: date) -> dict:
    """The document dict that chunk_document and replace_source expect."""
    return {
        "id": upload_index_id(source_id),
        "title": title,
        "url": "",
        "date_checked": today,
        "scheme_slug": program.scheme_slug if program else "",
        "program_slugs": [program.slug] if program else [],
        "cycle": "",
        "pages": pages,
    }


def _save(doc: dict, chunks: list[Chunk], vectors: list[list[float]]) -> None:
    with store.connect() as conn:
        store.ensure_schema(conn)
        store.replace_source(conn, doc, chunks, vectors)


def _delete(index_id: str) -> int:
    with store.connect() as conn:
        return store.delete_source(conn, index_id)


def index_source(
    source_id: int,
    file_path: str,
    program_id: int | None = None,
    title: str = "",
    *,
    embedder: Embedder = embed_texts,
    resolver: Resolver = resolve_program,
    saver: Saver = _save,
) -> dict:
    """Make an uploaded file searchable. Returns {"chunks": n}.

    Raises ValueError (unknown program) or ExtractionError (unreadable file) before anything
    is embedded or stored. If embedding fails, the previous chunks of this source are kept.
    """
    program = None
    if program_id is not None:
        program = resolver(program_id)
        if program is None:
            raise ValueError(f"Unknown program id {program_id}.")

    pages = extract_pages(file_path)
    doc = build_doc(source_id, title.strip() or Path(file_path).name, pages, program, date.today())
    chunks = chunk_document(doc, CHUNK_SIZE, CHUNK_OVERLAP)
    if not chunks:
        raise ExtractionError("No usable text found in the file.")

    vectors = embedder([embedding_input(doc["title"], c.text) for c in chunks])
    saver(doc, chunks, vectors)
    return {"chunks": len(chunks)}


def delete_source(source_id: int, *, deleter: Deleter = _delete) -> dict:
    """Remove every chunk of an uploaded source. Returns {"deleted": n}."""
    return {"deleted": deleter(upload_index_id(source_id))}
