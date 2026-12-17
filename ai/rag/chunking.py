"""Split cleaned sources into chunks. A chunk never crosses a page, so citations keep the right page."""
from __future__ import annotations

import re
from dataclasses import dataclass

_LEADERS = re.compile(r"\.{4,}|…{2,}|_{4,}|#{3,}|={3,}|-{4,}")  # dotted leaders and decoration lines
_SENTENCE_END = re.compile(r"(?<=[.!?;:])\s+")


@dataclass(frozen=True)
class Chunk:
    source_id: str
    page: int
    index: int  # position inside the source
    text: str


def normalize(text: str) -> str:
    return " ".join(_LEADERS.sub(" ", text).split())

_NUMBERING = re.compile(r"^\d+(\.\d+)*\.?$")


def looks_like_toc(text: str) -> bool:
    """Table of contents: a large share of tokens are page or section numbers ("1.2.1.", "26")."""
    tokens = text.split()
    if len(tokens) < 25:
        return False
    numeric = sum(1 for t in tokens if _NUMBERING.match(t))
    return numeric / len(tokens) > 0.2

def _split_long(unit: str, size: int) -> list[str]:
    """Cut a unit that is longer than `size` at word boundaries."""
    parts: list[str] = []
    current = ""
    for word in unit.split(" "):
        if current and len(current) + 1 + len(word) > size:
            parts.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        parts.append(current)
    return parts


def _tail(units: list[str], overlap: int) -> list[str]:
    """Last units of the previous chunk, up to `overlap` characters."""
    tail: list[str] = []
    total = 0
    for unit in reversed(units):
        if total + len(unit) + 1 > overlap:
            break
        tail.insert(0, unit)
        total += len(unit) + 1
    return tail


def split_text(text: str, size: int, overlap: int) -> list[str]:
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    units: list[str] = []
    for sentence in _SENTENCE_END.split(normalize(text)):
        if not sentence:
            continue
        units.extend(_split_long(sentence, size) if len(sentence) > size else [sentence])

    chunks: list[str] = []
    current: list[str] = []
    for unit in units:
        if current and len(" ".join(current)) + 1 + len(unit) > size:
            chunks.append(" ".join(current))
            current = _tail(current, overlap)
            while current and len(" ".join(current)) + 1 + len(unit) > size:
                current.pop(0)
        current.append(unit)
    if current:
        chunks.append(" ".join(current))
    return chunks


def chunk_document(doc: dict, size: int, overlap: int, keep_noise: bool = False) -> list[Chunk]:
    chunks: list[Chunk] = []
    for page in doc["pages"]:
        for text in split_text(page["text"], size, overlap):
            if not keep_noise and looks_like_toc(text):
                continue
            chunks.append(Chunk(doc["id"], page["page"], len(chunks), text))
    return chunks