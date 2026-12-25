"""Retrieval: embed the question, search pgvector, keep hits above the relevance threshold."""
from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Callable
from functools import partial

from ..config import get_settings
from .embeddings import embed_texts
from .store import chunks_at, connect, search



@dataclass(frozen=True)
class Hit:
    source_id: str
    title: str
    page: int
    url: str
    date_checked: str | None
    content: str
    score: float
    chunk_index: int = -1  # -1 = unknown position


def filter_hits(rows: list[dict], min_score: float, k: int) -> list[Hit]:
    """Sort by score, drop everything below the threshold, keep k. An empty list means "I don't know"."""
    kept = sorted((r for r in rows if r["score"] >= min_score), key=lambda r: r["score"], reverse=True)
    return [Hit(**r) for r in kept[:k]]


def retrieve_with_vector(
    vector: list[float],
    program_slug: str | None = None,
    scheme_slug: str | None = None,
    k: int | None = None,
    min_score: float | None = None,
) -> list[Hit]:
    settings = get_settings()
    k = k or settings.rag_top_k
    threshold = settings.rag_min_score if min_score is None else min_score
    with connect() as conn:
        rows = search(conn, vector, k, program_slug.lower() if program_slug else None, scheme_slug)
        return with_neighbours(filter_hits(rows, threshold, k), partial(chunks_at, conn))


def retrieve(
    question: str,
    program_slug: str | None = None,
    scheme_slug: str | None = None,
    k: int | None = None,
    min_score: float | None = None,
) -> list[Hit]:
    if not question.strip():
        return []
    [vector] = embed_texts([question], task_type="RETRIEVAL_QUERY")
    return retrieve_with_vector(vector, program_slug, scheme_slug, k, min_score)

def with_neighbours(hits: list[Hit], fetch: Callable[[str, list[int]], list[dict]]) -> list[Hit]:
    """Add the chunk before and after each hit, so split table rows stay whole."""
    if any(h.chunk_index < 0 for h in hits):
        return hits
    found = {(h.source_id, h.chunk_index): h for h in hits}
    for hit in hits:
        for row in fetch(hit.source_id, [hit.chunk_index - 1, hit.chunk_index + 1]):
            key = (row["source_id"], row["chunk_index"])
            found.setdefault(key, Hit(**row, score=hit.score))
    sources = list(dict.fromkeys(h.source_id for h in hits))  # best source first
    return sorted(found.values(), key=lambda h: (sources.index(h.source_id), h.chunk_index))