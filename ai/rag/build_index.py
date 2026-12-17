"""Index the cleaned sources: python -m ai.rag.build_index [--rebuild] [--query "question"]"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .chunking import chunk_document
from .embeddings import embed_texts, embedding_input
from .store import connect, ensure_schema, indexed_source_ids, nearest, replace_source

CLEAN = Path(__file__).resolve().parent.parent / "data" / "sources" / "clean"
CHUNK_SIZE, CHUNK_OVERLAP = 900, 150  # setting B, confirmed in A6


def load_docs() -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(CLEAN.glob("*.json"))]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true", help="re-embed sources that are already indexed")
    parser.add_argument("--query", help="run one similarity query after indexing")
    parser.add_argument("--source", action="append", help="only this source id (repeatable); implies --rebuild")
    args = parser.parse_args()

    with connect() as conn:
        ensure_schema(conn)
        wanted = set(args.source or [])
        done = set() if (args.rebuild or wanted) else indexed_source_ids(conn)
        for doc in load_docs():
            if wanted and doc["id"] not in wanted:
                continue
            if doc["id"] in done:
                print(f"skip   {doc['id']} (already indexed)")
                continue
            chunks = chunk_document(doc, CHUNK_SIZE, CHUNK_OVERLAP)
            vectors = embed_texts([embedding_input(doc["title"], c.text) for c in chunks])
            replace_source(conn, doc, chunks, vectors)
            print(f"indexed {doc['id']}: {len(chunks)} chunks")

        if args.query:
            [vector] = embed_texts([args.query], task_type="RETRIEVAL_QUERY")
            for hit in nearest(conn, vector, k=3):
                print(f"{hit['score']:.3f}  {hit['source_id']} p.{hit['page']}  {hit['content'][:120]}...")


if __name__ == "__main__":
    main()