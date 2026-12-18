from __future__ import annotations

import logging

from ai import answer_question
from programs.models import Program

from .models import ChatMessage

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