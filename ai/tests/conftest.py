import pytest


@pytest.fixture(autouse=True)
def _rag_stub_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test hits the network unless it sets RAG_MODE itself."""
    monkeypatch.setenv("RAG_MODE", "stub")