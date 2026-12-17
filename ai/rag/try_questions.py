"""Live check of the whole pipeline on the test questions: python -m ai.rag.try_questions [id ...]"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

from .pipeline import answer_question_real

QUESTIONS = Path(__file__).resolve().parent.parent / "data" / "rag_questions.yaml"


def main(ids: list[str]) -> None:
    for q in yaml.safe_load(QUESTIONS.read_text(encoding="utf-8")):
        if ids and q["id"] not in ids:
            continue
        expected = ", ".join(q["sources"]) if q["sources"] else "refuse (found=False)"
        result = answer_question_real(q["q"], None)
        print(f"\n=== {q['id']}  expected: {expected}")
        print(f"Q: {q['q']}")
        print(f"found={result['found']}\nA: {result['answer']}")
        for c in result["citations"]:
            print(f"  - {c['source']} | p.{c['page']} | {c['url']}")


if __name__ == "__main__":
    main(sys.argv[1:])