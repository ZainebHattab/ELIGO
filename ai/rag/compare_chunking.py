"""Compare chunk settings without any API call: python -m ai.rag.compare_chunking [question_id]"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

from .chunking import Chunk, chunk_document

DATA = Path(__file__).resolve().parent.parent / "data"
SETTINGS = {"A": (500, 80), "B": (900, 150), "C": (1500, 200)}  # (size, overlap) in characters


def load_docs() -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in (DATA / "sources" / "clean").glob("*.json")]


def best_chunk(chunks: list[Chunk], question: dict) -> tuple[float, Chunk | None]:
    """Best share of the question's keywords (those present on a page) found together in one chunk."""
    best_ratio, best = 0.0, None
    for source_id in question["sources"]:
        for page in {c.page for c in chunks if c.source_id == source_id}:
            page_chunks = [c for c in chunks if c.source_id == source_id and c.page == page]
            page_text = " ".join(c.text for c in page_chunks).lower()
            present = [k.lower() for k in question["keywords"] if k.lower() in page_text]
            if not present:
                continue
            for chunk in page_chunks:
                ratio = sum(k in chunk.text.lower() for k in present) / len(present)
                if ratio > best_ratio:
                    best_ratio, best = ratio, chunk
    return best_ratio, best


def main(show: str | None = None) -> None:
    docs = load_docs()
    questions = [q for q in yaml.safe_load((DATA / "rag_questions.yaml").read_text(encoding="utf-8")) if q["sources"]]
    for name, (size, overlap) in SETTINGS.items():
        chunks = [c for doc in docs for c in chunk_document(doc, size, overlap)]
        results = {q["id"]: best_chunk(chunks, q) for q in questions}
        mean = sum(r for r, _ in results.values()) / len(results)
        avg_len = sum(len(c.text) for c in chunks) / len(chunks)
        print(f"\n[{name}] size={size} overlap={overlap}: {len(chunks)} chunks, avg {avg_len:.0f} chars, "
              f"keywords kept together {mean:.2f}")
        print("   per question:", {qid: round(r, 2) for qid, (r, _) in results.items()})
        if show and results.get(show) and results[show][1]:
            chunk = results[show][1]
            print(f"   chunk for {show} ({chunk.source_id} p.{chunk.page}, {len(chunk.text)} chars): {chunk.text[:300]}...")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)