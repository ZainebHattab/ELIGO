"""Why do questions miss? python -m ai.rag.diagnose"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from .calibrate import QUESTIONS, is_hit
from .embeddings import embed_texts
from .store import connect, search

CLEAN = Path(__file__).resolve().parent.parent / "data" / "sources" / "clean"
DEEP = 60


def main() -> None:
    docs = {d["id"]: d for d in (json.loads(p.read_text(encoding="utf-8")) for p in CLEAN.glob("*.json"))}
    questions = [q for q in yaml.safe_load(QUESTIONS.read_text(encoding="utf-8")) if q["sources"]]
    vectors = embed_texts([q["q"] for q in questions], task_type="RETRIEVAL_QUERY")

    with connect() as conn:
        for q, vector in zip(questions, vectors, strict=True):
            rows = search(conn, vector, DEEP)
            rank = next((i + 1 for i, r in enumerate(rows) if is_hit(q, [r])), None)
            best = rows[rank - 1]["score"] if rank else None
            print(f"\n{q['id']}: {q['q']}")
            print("  top5:", ", ".join(f"{r['source_id']} p.{r['page']} ({r['score']:.2f})" for r in rows[:5]))
            print(f"  first correct chunk: rank {rank} (score {best:.3f})" if rank else f"  first correct chunk: NOT in top {DEEP}")

            doc = docs[q["sources"][0]]
            slug = doc["program_slugs"][0]
            filtered = search(conn, vector, 5, slug, doc.get("scheme_slug"))
            print(f"  with program filter {slug}: hit@5={'Y' if is_hit(q, filtered) else 'N'}")


if __name__ == "__main__":
    main()