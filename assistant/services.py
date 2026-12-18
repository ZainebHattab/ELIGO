from __future__ import annotations

import logging

from django.utils import timezone

from ai import answer_question
from programs.models import Program

from .models import ChatMessage, KnowledgeSource

log = logging.getLogger(__name__)

MAX_QUESTION_LENGTH = 1000


class AssistantUnavailable(Exception):
    """The AI call failed (in live mode answer_question raises when Gemini fails)."""


def ask(user, question: str, program: Program | None = None) -> ChatMessage:
    """Ask the assistant and store the exchange.

    - Empty question: ValueError (the view validates first, this is a safety net).
    - AI failure: AssistantUnavailable, and NOTHING is stored (a message needs an answer,
      and a failed call is not a real "I don't know").
    - "I don't know" (found=False) is a normal answer and is stored.
    """
    question = (question or "").strip()
    if not question:
        raise ValueError("The question is empty.")
    question = question[:MAX_QUESTION_LENGTH]

    try:
        result = answer_question(question, program.pk if program else None)
    except Exception as exc:  # any provider error must become the "temporarily unavailable" state
        log.exception("answer_question failed")
        raise AssistantUnavailable from exc

    return ChatMessage.objects.create(
        user=user,
        program=program,
        question=question,
        answer=result["answer"],
        citations=result["citations"],
        found=result["found"],
    )

# --- Knowledge sources (admin upload and indexing, #25 / G5) -------------------------------

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_UPLOAD_SUFFIXES = (".pdf", ".txt", ".md")


def index_knowledge_source(source: KnowledgeSource) -> KnowledgeSource:
    """Run the Data & AI pole's index_source() on an uploaded file and record the outcome.

    Never raises: a failure is stored in status/error_message so the admin sees it.
    In RAG_MODE=stub the file is checked and chunked but not stored, so it stays "pending".
    """
    from ai.rag import IndexingError, index_source

    program = source.program
    scheme = program.scheme if program else source.scheme
    try:
        result = index_source(
            source.pk, source.file.path, program.pk if program else None,
            title=source.title, url=source.source_url, scheme_slug=scheme.slug if scheme else "",
        )
    except IndexingError as exc:
        source.status, source.error_message, source.chunk_count = KnowledgeSource.Status.FAILED, str(exc), 0
    except Exception as exc:  # provider or database failure
        log.exception("index_source failed for %s", source.pk)
        source.status, source.chunk_count = KnowledgeSource.Status.FAILED, 0
        source.error_message = f"Indexing failed ({type(exc).__name__}). Try again later. {exc}"[:1000]
    else:
        source.chunk_count = result["chunks"]
        if result.get("stored"):
            source.status, source.error_message, source.indexed_at = KnowledgeSource.Status.INDEXED, "", timezone.now()
        else:
            source.status = KnowledgeSource.Status.PENDING
            source.error_message = "Checked in stub mode (RAG_MODE=stub): set RAG_MODE=live to make it searchable."
    source.save(update_fields=["status", "chunk_count", "error_message", "indexed_at"])
    return source


def delete_knowledge_source(source: KnowledgeSource) -> None:
    """Remove the indexed chunks, the stored file and the row."""
    from ai.rag import remove_source

    try:
        remove_source(source.pk)
    except Exception:  # the row must still go; orphan chunks are harmless and replaced on re-upload
        log.exception("remove_source failed for %s", source.pk)
    if source.file:
        source.file.delete(save=False)
    source.delete()
