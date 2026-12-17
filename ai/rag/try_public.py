"""Live check of the PUBLIC answer_question().

Usage: python -m ai.rag.try_public "question" [program_id]
"""
import os
import sys

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()  # needed for program_id: the resolver reads programs.models.Program

from ai import answer_question  # noqa: E402
from ai.rag.answering import get_rag_mode  # noqa: E402

EXPECTED_KEYS = {"answer", "citations", "found"}
CITATION_KEYS = {"source", "page", "url", "snippet"}


def check_shape(result: dict) -> list[str]:
    """Return a list of contract problems (empty = OK)."""
    problems: list[str] = []
    if set(result) != EXPECTED_KEYS:
        problems.append(f"keys are {sorted(result)}, expected {sorted(EXPECTED_KEYS)}")
        return problems
    if not isinstance(result["answer"], str):
        problems.append("answer is not a str")
    if not isinstance(result["found"], bool):
        problems.append("found is not a bool")
    if not result["found"] and result["citations"]:
        problems.append("found=False but citations is not empty")
    if result["found"] and not result["citations"]:
        problems.append("found=True but no citation")
    for citation in result["citations"]:
        missing = CITATION_KEYS - set(citation)
        if missing:
            problems.append(f"citation missing keys: {sorted(missing)}")
    return problems


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit('Usage: python -m ai.rag.try_public "question" [program_id]')
    question = sys.argv[1]
    program_id = int(sys.argv[2]) if len(sys.argv) > 2 else None

    print(f"RAG_MODE={get_rag_mode()}  program_id={program_id}")
    result = answer_question(question, program_id)

    print(f"found={result['found']}")
    print(f"A: {result['answer']}")
    for citation in result["citations"]:
        print(f"  - {citation['source']} | p.{citation['page']} | {citation['url']}")
    problems = check_shape(result)
    print("CONTRACT:", "OK" if not problems else problems)


if __name__ == "__main__":
    main()