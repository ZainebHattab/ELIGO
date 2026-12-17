"""Is the index faithful? python -m ai.rag.diagnose_index"""
from __future__ import annotations

from pgvector import Vector

import yaml

from .calibrate import QUESTIONS, is_hit
from .embeddings import embed_texts, embedding_input
from .store import connect, search


def main() -> None:
    questions = [q for q in yaml.safe_load(QUESTIONS.read_text(encoding="utf-8")) if q["sources"]]
    vectors = embed_texts([q["q"] for q in questions], task_type="RETRIEVAL_QUERY")

    with connect() as conn:
        total = conn.execute("SELECT count(*) FROM rag_chunk").fetchone()[0]
        for q, vector in zip(questions, vectors, strict=True):
            rows = search(conn, vector, total)  # every chunk, ranked
            rank = next((i + 1 for i, r in enumerate(rows) if is_hit(q, [r])), None)
            print(f"\n{q['id']}: first correct chunk at rank {rank} of {total}")
            if rank is None:
                continue
            row = rows[rank - 1]
            [fresh] = embed_texts([embedding_input(row["title"], row["content"])])
            same = conn.execute(
                "SELECT 1 - (embedding <=> %s) FROM rag_chunk WHERE source_id = %s AND content = %s",
                (Vector(fresh), row["source_id"], row["content"]),
            ).fetchone()[0]
            print(f"  {row['source_id']} p.{row['page']} score={row['score']:.3f}  stored-vs-fresh similarity={same:.4f}")
            print(f"  {row['content'][:160]}...")


if __name__ == "__main__":
    main()