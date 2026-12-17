"""One call to the LLM (Gemini). Only retrieved public text and the question are sent, never a student profile."""
from __future__ import annotations

from google import genai
from google.genai import types as genai_types

from ..config import get_settings
from .embeddings import with_retry


def generate(prompt: str) -> str:
    settings = get_settings()
    client = genai.Client(
        api_key=settings.llm_api_key,
        http_options=genai_types.HttpOptions(timeout=settings.llm_timeout_seconds * 1000),
    )
    config = genai_types.GenerateContentConfig(temperature=0.0, max_output_tokens=1024)
    response = with_retry(lambda: client.models.generate_content(
        model=settings.llm_model, contents=prompt, config=config))
    return (response.text or "").strip()