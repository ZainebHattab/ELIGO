"""Gemini embeddings with batching and retry. Only public documents and test questions go through here."""
from __future__ import annotations

import time
import hashlib
import json
from pathlib import Path
from collections.abc import Callable
from typing import TypeVar

from google import genai
from google.genai import types as genai_types

from ..config import get_settings

EMBEDDING_DIM = 768
BATCH_SIZE = 20
PAUSE_SECONDS = 1.0
RETRYABLE_CODES = {429, 500, 502, 503, 504}

T = TypeVar("T")


def with_retry(fn: Callable[[], T], attempts: int = 6, base: float = 5.0, sleep: Callable[[float], None] = time.sleep) -> T:
    """Call fn; on a rate-limit or server error wait base, 2*base, 4*base... (max 60 s) and try again."""
    for attempt in range(attempts):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - we re-raise anything that is not retryable
            code = getattr(exc, "code", None)
            retryable = code in RETRYABLE_CODES or isinstance(exc, (ConnectionError, TimeoutError))
            if not retryable or attempt == attempts - 1:
                raise
            sleep(min(base * 2**attempt, 60.0))
    raise RuntimeError("unreachable")


def embedding_input(title: str, text: str) -> str:
    return f"{title}\n\n{text}"


def _client() -> genai.Client:
    return genai.Client(api_key=get_settings().llm_api_key)


def embed_texts(texts: list[str], task_type: str = "RETRIEVAL_DOCUMENT") -> list[list[float]]:
    """Embed texts in small batches. Use RETRIEVAL_QUERY for a user question."""
    settings = get_settings()
    client = _client()
    config = genai_types.EmbedContentConfig(task_type=task_type, output_dimensionality=EMBEDDING_DIM)
    vectors: list[list[float]] = []
    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start:start + BATCH_SIZE]
        response = with_retry(lambda: client.models.embed_content(
            model=settings.embedding_model, contents=batch, config=config))
        vectors.extend(list(e.values) for e in response.embeddings)
        if start + BATCH_SIZE < len(texts):
            time.sleep(PAUSE_SECONDS)
    return vectors

CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "cache" / "embeddings.jsonl"


def _cache_key(text: str, task_type: str, model: str) -> str:
    return hashlib.sha256(f"{model}|{EMBEDDING_DIM}|{task_type}|{text}".encode()).hexdigest()


def _load_cache() -> dict[str, list[float]]:
    if not CACHE_PATH.exists():
        return {}
    items = (json.loads(line) for line in CACHE_PATH.read_text(encoding="utf-8").splitlines() if line.strip())
    return {item["k"]: item["v"] for item in items}


def _append_cache(items: list[tuple[str, list[float]]]) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CACHE_PATH.open("a", encoding="utf-8") as f:
        for key, vector in items:
            f.write(json.dumps({"k": key, "v": vector}) + "\n")


def with_retry(fn: Callable[[], T], attempts: int = 6, base: float = 5.0, sleep: Callable[[float], None] = time.sleep) -> T:
    """Call fn; on a rate-limit or server error wait base, 2*base, 4*base... (max 60 s) and try again.
    A daily quota error is never retried: waiting a minute cannot fix it."""
    for attempt in range(attempts):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - we re-raise anything that is not retryable
            code = getattr(exc, "code", None)
            daily = "per day" in str(exc).lower() or "perday" in str(exc).lower()
            retryable = code in RETRYABLE_CODES or isinstance(exc, (ConnectionError, TimeoutError))
            if daily or not retryable or attempt == attempts - 1:
                raise
            sleep(min(base * 2**attempt, 60.0))
    raise RuntimeError("unreachable")


def embed_texts(texts: list[str], task_type: str = "RETRIEVAL_DOCUMENT") -> list[list[float]]:
    """Embed texts in small batches. Every vector is cached on disk, so a text is never paid for twice."""
    settings = get_settings()
    cache = _load_cache()
    keys = [_cache_key(t, task_type, settings.embedding_model) for t in texts]
    missing = [i for i, key in enumerate(keys) if key not in cache]
    if missing:
        client = _client()
        config = genai_types.EmbedContentConfig(task_type=task_type, output_dimensionality=EMBEDDING_DIM)
        for start in range(0, len(missing), BATCH_SIZE):
            positions = missing[start:start + BATCH_SIZE]
            batch = [texts[i] for i in positions]
            response = with_retry(lambda: client.models.embed_content(
                model=settings.embedding_model, contents=batch, config=config))
            new = [list(e.values) for e in response.embeddings]
            _append_cache([(keys[i], v) for i, v in zip(positions, new, strict=True)])
            cache.update({keys[i]: v for i, v in zip(positions, new, strict=True)})
            if start + BATCH_SIZE < len(missing):
                time.sleep(PAUSE_SECONDS)
    return [cache[key] for key in keys]