"""Measure hit-rate and relevance scores: python -m ai.rag.calibrate"""
from __future__ import annotations

from pathlib import Path

import yaml

from .embeddings import embed_texts
from .store import connect, search

QUESTIONS = Path(__file__).resolve().parent.parent / "data" / "rag_questions.yaml"
KS = (1, 3, 5)


def is_hit(question: dict, rows: list[dict]) -> bool:
    for row in rows:
        if row["source_id"] not in question["sources"]:
            continue
        text = row["content"].lower()
        if not question["keywords"] or any(k.lower() in text for k in question["keywords"]):
            return True
    return False


def main() -> None:
    questions = yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))
    vectors = embed_texts([q["q"] for q in questions], task_type="RETRIEVAL_QUERY")
    on_scores: list[float] = []
    off_scores: list[float] = []
    hits = {k: 0 for k in KS}
    on_count = 0

    with connect() as conn:
        counts = conn.execute("SELECT source_id, count(*) FROM rag_chunk GROUP BY 1 ORDER BY 1").fetchall()
        print("Indexed:", ", ".join(f"{s}={n}" for s, n in counts), "\n")

        for q, vector in zip(questions, vectors, strict=True):
            rows = search(conn, vector, max(KS))
            top = rows[0]
            offtopic = not q["sources"]
            if offtopic:
                off_scores.append(top["score"])
                print(f"{q['id']:5} OFF  top1={top['score']:.3f}  {top['source_id']} p.{top['page']}")
                continue
            on_count += 1
            on_scores.append(top["score"])
            flags = {k: is_hit(q, rows[:k]) for k in KS}
            for k, ok in flags.items():
                hits[k] += ok
            print(f"{q['id']:5} top1={top['score']:.3f}  {top['source_id']} p.{top['page']}  "
                  + "  ".join(f"hit@{k}={'Y' if ok else 'N'}" for k, ok in flags.items()))

    print("\nHit-rate: " + "  ".join(f"@{k}={hits[k]}/{on_count}" for k in KS))
    low, high = min(on_scores), max(off_scores)
    print(f"Lowest on-topic top1 = {low:.3f} | highest off-topic top1 = {high:.3f}")
    if low > high:
        print(f"Separable. Suggested RAG_MIN_SCORE = {(low + high) / 2:.2f}")
    else:
        print("NOT separable with a single threshold: paste this output, we will add a second filter.")


if __name__ == "__main__":
    main()