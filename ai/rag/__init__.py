"""RAG package. The public functions are re-exported so `from ai.rag import answer_question` keeps working."""
from .answering import IS_STUB, answer_question, index_source

__all__ = ["IS_STUB", "answer_question", "index_source"]