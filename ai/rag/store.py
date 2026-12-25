"""pgvector storage for RAG chunks (plain SQL, independent of Django migrations)."""
from __future__ import annotations

import os
from contextlib import contextmanager
from collections.abc import Iterator

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector

from .embeddings import EMBEDDING_DIM

SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS rag_chunk (
    id            BIGSERIAL PRIMARY KEY,
    source_id     TEXT NOT NULL,
    chunk_index   INTEGER NOT NULL,
    title         TEXT NOT NULL,
    page          INTEGER NOT NULL,
    url           TEXT NOT NULL,
    date_checked  DATE,
    scheme_slug   TEXT NOT NULL DEFAULT '',
    program_slugs TEXT[] NOT NULL DEFAULT '{{}}',
    cycle         TEXT NOT NULL DEFAULT '',
    content       TEXT NOT NULL,
    embedding     vector({EMBEDDING_DIM}) NOT NULL,
    UNIQUE (source_id, chunk_index)
);
"""


@contextmanager
def connect() -> Iterator[psycopg.Connection]:
    if os.environ.get("DATABASE_URL"):  # hosted Postgres (Render, Railway)
        conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    else:
        conn = psycopg.connect(
            host=os.environ.get("DB_HOST", "db"),
            port=os.environ.get("DB_PORT", "5432"),
            dbname=os.environ["POSTGRES_DB"],
            user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],
            autocommit=True,
        )
    try:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.commit()
        register_vector(conn)
        yield conn
    finally:
        conn.close()


def ensure_schema(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA)
    conn.commit()


def indexed_source_ids(conn: psycopg.Connection) -> set[str]:
    return {row[0] for row in conn.execute("SELECT DISTINCT source_id FROM rag_chunk")}


def replace_source(conn: psycopg.Connection, doc: dict, chunks: list, vectors: list[list[float]]) -> None:
    """Delete then insert all chunks of one source in a single transaction."""
    with conn.transaction():
        conn.execute("DELETE FROM rag_chunk WHERE source_id = %s", (doc["id"],))
        conn.cursor().executemany(
            "INSERT INTO rag_chunk (source_id, chunk_index, title, page, url, date_checked, scheme_slug,"
            " program_slugs, cycle, content, embedding) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            [
                (doc["id"], c.index, doc["title"], c.page, doc["url"], doc.get("date_checked"),
                 doc.get("scheme_slug", ""), doc.get("program_slugs", []), doc.get("cycle", "") or "",
                 c.text, Vector(v))
                for c, v in zip(chunks, vectors, strict=True)
            ],
        )


def nearest(conn: psycopg.Connection, query_vector: list[float], k: int = 5) -> list[dict]:
    """Plain top-k by cosine similarity (A6 adds the threshold and the program filter)."""
    rows = conn.execute(
        "SELECT source_id, page, content, 1 - (embedding <=> %s) AS score FROM rag_chunk"
        " ORDER BY embedding <=> %s LIMIT %s",
        (Vector(query_vector), Vector(query_vector), k),
    ).fetchall()
    return [{"source_id": r[0], "page": r[1], "content": r[2], "score": float(r[3])} for r in rows]

def search(
    conn: psycopg.Connection,
    query_vector: list[float],
    k: int,
    program_slug: str | None = None,
    scheme_slug: str | None = None,
) -> list[dict]:
    """Top-k by cosine similarity. With a program: its own chunks + scheme-level chunks (no program tag)."""
    rows = conn.execute(
        """
        SELECT source_id, title, page, url, date_checked, content, 1 - (embedding <=> %(v)s) AS score, chunk_index
        FROM rag_chunk
        WHERE %(p)s::text IS NULL
           OR %(p)s::text = ANY(program_slugs)
           OR (cardinality(program_slugs) = 0 AND scheme_slug = %(s)s::text)
        ORDER BY embedding <=> %(v)s
        LIMIT %(k)s
        """,
        {"v": Vector(query_vector), "p": program_slug, "s": scheme_slug or "", "k": k},
    ).fetchall()
    return [
        {"source_id": r[0], "title": r[1], "page": r[2], "url": r[3],
         "date_checked": str(r[4]) if r[4] else None, "content": r[5], "score": float(r[6]), "chunk_index": r[7]}
        for r in rows
    ]

def delete_source(conn: psycopg.Connection, source_id: str) -> int:
    """Delete every chunk of one source. Returns the number of rows removed."""
    return conn.execute("DELETE FROM rag_chunk WHERE source_id = %s", (source_id,)).rowcount

def chunks_at(conn: psycopg.Connection, source_id: str, indexes: list[int]) -> list[dict]:
    """Chunks of one source at the given positions (no score)."""
    rows = conn.execute(
        "SELECT source_id, title, page, url, date_checked, content, chunk_index FROM rag_chunk"
        " WHERE source_id = %s AND chunk_index = ANY(%s)",
        (source_id, indexes),
    ).fetchall()
    return [
        {"source_id": r[0], "title": r[1], "page": r[2], "url": r[3],
         "date_checked": str(r[4]) if r[4] else None, "content": r[5], "chunk_index": r[6]}
        for r in rows
    ]