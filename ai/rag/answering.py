"""RAG assistant (Sprint 3, gate G4). Skeleton only: returns the "I don't know" state."""
from __future__ import annotations
import os
from ..types import AnswerResult

IS_STUB = True


def answer_question_stub(question: str, program_id: int | None = None) -> AnswerResult:
    """Stub: fixed answer. An empty question or "unknown" gives the "I don't know" state."""
    if question.strip().lower() in ("", "unknown"):
        return {
            "answer": "I don't have enough information in the indexed sources to answer this yet.",
            "citations": [],
            "found": False,
        }
    return {
        "answer": "[STUB] This is a sample answer based on one source.",
        "citations": [{
            "source": "STUB source (not a real document)",
            "page": 1,
            "url": "https://example.org/stub.pdf",
            "snippet": "Sample excerpt used to build the chat page.",
        }],
        "found": True,
    }


def get_rag_mode() -> str:
    """'stub' (default) or 'live'. Read at call time so tests can change it."""
    mode = os.environ.get("RAG_MODE", "stub").strip().lower()
    if mode not in ("stub", "live"):
        raise ValueError(f"RAG_MODE must be 'stub' or 'live', got {mode!r}")
    return mode


def answer_question(question: str, program_id: int | None):
    """Frozen contract. Dispatches on RAG_MODE; output shape is identical."""
    if get_rag_mode() == "live":
        # Imported here so stub mode never loads the Gemini/pgvector code.
        from .pipeline import answer_question_real

        return answer_question_real(question, program_id)
    return answer_question_stub(question, program_id)


def index_source(source_id: int, file_path: str, program_id: int | None = None, **kwargs) -> dict:
    """Outside the frozen contract (task A9, G5). Returns {"chunks": int, "stored": bool}; see indexing.py."""
    from .indexing import index_source as _index_source

    return _index_source(source_id, file_path, program_id, **kwargs)
