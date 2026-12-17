"""The RAG answer: resolve program, retrieve, ask the LLM, build citations. Dependencies are injected for tests."""
from __future__ import annotations

from collections.abc import Callable

from ..types import AnswerResult
from .llm import generate
from .programs import ProgramRef, resolve_program
from .prompt import (
    NOT_FOUND_TOKEN, REFUSAL, build_citations, build_prompt, detect_language, referenced_numbers, strip_markers,
)
from .retrieval import Hit, retrieve

Retriever = Callable[[str, str | None, str | None], list[Hit]]
Llm = Callable[[str], str]
Resolver = Callable[[int], ProgramRef | None]


def _refusal(question: str) -> AnswerResult:
    """The "I don't know" state: never an invented answer, never citations."""
    return {"answer": REFUSAL[detect_language(question)], "citations": [], "found": False}


def run_answer(question: str, program_id: int | None, retriever: Retriever, llm: Llm, resolver: Resolver) -> AnswerResult:
    if not question.strip():
        return _refusal(question)

    program_slug = scheme_slug = None
    if program_id is not None:
        program = resolver(program_id)
        if program is None:  # unknown program: never fall back to searching everything
            return _refusal(question)
        program_slug, scheme_slug = program.slug, program.scheme_slug

    hits = retriever(question, program_slug, scheme_slug)
    if not hits:  # nothing above the relevance threshold
        return _refusal(question)

    raw = llm(build_prompt(question, hits)).strip()
    if not raw or raw.strip("`'\" ").upper().startswith(NOT_FOUND_TOKEN):
        return _refusal(question)

    answer = strip_markers(raw)
    citations = build_citations(hits, referenced_numbers(raw, len(hits)))
    if not answer or not citations:
        return _refusal(question)
    return {"answer": answer, "citations": citations, "found": True}


def answer_question_real(question: str, program_id: int | None = None) -> AnswerResult:
    """Same signature and output as the frozen answer_question(); A8 swaps the stub for this."""
    return run_answer(question, program_id, retrieve, generate, resolve_program)