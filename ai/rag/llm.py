"""One call to the LLM (Gemini).

The assistant sends only retrieved public text and the question. Generation (ai/generation.py) sends
the whitelisted GENERATION_INPUT fields, only for students who ticked the AI consent box.
"""
from __future__ import annotations

from google import genai
from google.genai import types as genai_types

from ..config import get_settings
from .embeddings import with_retry


def generate(prompt: str, temperature: float = 0.0, max_output_tokens: int = 1024) -> str:
    settings = get_settings()
    client = genai.Client(
        api_key=settings.llm_api_key,
        http_options=genai_types.HttpOptions(timeout=settings.llm_timeout_seconds * 1000),
    )
    config = genai_types.GenerateContentConfig(temperature=temperature, max_output_tokens=max_output_tokens)
    response = with_retry(lambda: client.models.generate_content(
        model=settings.llm_model, contents=prompt, config=config))
    return (response.text or "").strip()