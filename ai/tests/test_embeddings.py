import pytest

from ai.rag.embeddings import embedding_input, with_retry
from types import SimpleNamespace 
import ai.rag.embeddings as emb

class FakeApiError(Exception):
    def __init__(self, code: int) -> None:
        super().__init__(f"error {code}")
        self.code = code


def test_retry_succeeds_after_rate_limits():
    calls, waits = [], []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise FakeApiError(429)
        return "ok"

    assert with_retry(flaky, sleep=waits.append) == "ok"
    assert waits == [5.0, 10.0]


def test_retry_does_not_hide_a_client_error():
    def bad():
        raise FakeApiError(400)

    with pytest.raises(FakeApiError):
        with_retry(bad, sleep=lambda _: None)


def test_retry_gives_up_after_all_attempts():
    calls = []

    def always_down():
        calls.append(1)
        raise FakeApiError(503)

    with pytest.raises(FakeApiError):
        with_retry(always_down, attempts=3, sleep=lambda _: None)
    assert len(calls) == 3


def test_embedding_input_starts_with_the_title():
    assert embedding_input("DAAD entry", "text here").startswith("DAAD entry")

def test_daily_quota_error_is_not_retried():
    calls = []

    def quota():
        calls.append(1)
        raise FakeApiError(429)

    err = FakeApiError(429)
    err.args = ("Embed content requests per day limit exceeded on Free Tier",)

    def quota_daily():
        calls.append(1)
        raise err

    with pytest.raises(FakeApiError):
        with_retry(quota_daily, sleep=lambda _: None)
    assert len(calls) == 1


class _FakeModels:
    def __init__(self) -> None:
        self.texts_sent = 0

    def embed_content(self, model, contents, config):
        self.texts_sent += len(contents)
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[float(len(t))]) for t in contents])


def test_cache_means_a_text_is_never_embedded_twice(tmp_path, monkeypatch):
    fake = SimpleNamespace(models=_FakeModels())
    monkeypatch.setattr(emb, "_client", lambda: fake)
    monkeypatch.setattr(emb, "CACHE_PATH", tmp_path / "cache.jsonl")
    monkeypatch.setattr(emb.time, "sleep", lambda _: None)

    assert emb.embed_texts(["a", "bb"]) == [[1.0], [2.0]]
    assert emb.embed_texts(["bb", "a", "ccc"]) == [[2.0], [1.0], [3.0]]
    assert fake.models.texts_sent == 3  # a, bb, then only ccc