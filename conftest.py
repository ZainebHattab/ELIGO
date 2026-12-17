import pytest

@pytest.fixture(autouse=True)
def _rag_stub(monkeypatch):
    monkeypatch.setenv("RAG_MODE", "stub")