import pytest

from ai.rag import answering


def test_default_mode_is_stub(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RAG_MODE", raising=False)
    assert answering.get_rag_mode() == "stub"


def test_invalid_mode_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RAG_MODE", "banana")
    with pytest.raises(ValueError):
        answering.get_rag_mode()


def test_live_mode_calls_real_function(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RAG_MODE", "live")
    calls: list[tuple[str, int | None]] = []

    def fake_real(question: str, program_id: int | None) -> dict:
        calls.append((question, program_id))
        return {"answer": "x", "citations": [], "found": False}

    monkeypatch.setattr("ai.rag.pipeline.answer_question_real", fake_real)
    result = answering.answer_question("hello", 3)
    assert calls == [("hello", 3)]
    assert result["found"] is False


def test_stub_mode_never_calls_real_function(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RAG_MODE", "stub")

    def boom(*args: object, **kwargs: object) -> None:
        raise AssertionError("real pipeline must not run in stub mode")

    monkeypatch.setattr("ai.rag.pipeline.answer_question_real", boom)
    result = answering.answer_question("hello", None)
    assert set(result) == {"answer", "citations", "found"}