from __future__ import annotations

import pytest

from ai.rag import indexing
from ai.rag.extract import ExtractionError
from ai.rag.indexing import delete_source, index_source
from ai.rag.programs import ProgramRef

PROGRAM = ProgramRef(slug="prg-s01", scheme_slug="stipendium_hungaricum")


def resolver(program_id: int):
    return PROGRAM if program_id == 1 else None


def fake_embedder(texts: list[str]) -> list[list[float]]:
    return [[0.0] * 768 for _ in texts]


class Saver:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, doc, chunks, vectors) -> None:
        self.calls.append((doc, chunks, vectors))


@pytest.fixture
def note(tmp_path):
    f = tmp_path / "rules.txt"
    f.write_text("The internal deadline is 3 March. " * 5, encoding="utf-8")
    return f


def run(note, saver, program_id=None, title="", embedder=fake_embedder):
    return index_source(7, str(note), program_id, title, embedder=embedder, resolver=resolver, saver=saver)


def test_tags_chunks_with_program_and_scheme(note):
    saver = Saver()
    result = run(note, saver, program_id=1, title="My rules")
    doc, chunks, vectors = saver.calls[0]
    assert result == {"chunks": len(chunks)} and len(chunks) == len(vectors) >= 1
    assert doc["id"] == "upload-7" and doc["title"] == "My rules"
    assert doc["program_slugs"] == ["prg-s01"] and doc["scheme_slug"] == "stipendium_hungaricum"
    assert all(c.page == 1 and c.source_id == "upload-7" for c in chunks)


def test_without_program_has_no_tags(note):
    saver = Saver()
    run(note, saver)
    doc = saver.calls[0][0]
    assert doc["program_slugs"] == [] and doc["scheme_slug"] == ""


def test_title_defaults_to_file_name(note):
    saver = Saver()
    run(note, saver)
    assert saver.calls[0][0]["title"] == "rules.txt"


def test_unknown_program_stores_nothing(note):
    saver = Saver()
    with pytest.raises(ValueError, match="Unknown program"):
        run(note, saver, program_id=99)
    assert saver.calls == []


def test_embedding_failure_keeps_old_chunks(note):
    saver = Saver()

    def boom(texts):
        raise RuntimeError("quota")

    with pytest.raises(RuntimeError):
        run(note, saver, embedder=boom)
    assert saver.calls == []


def test_unreadable_file_stores_nothing(tmp_path):
    f = tmp_path / "x.docx"
    f.write_bytes(b"x")
    saver = Saver()
    with pytest.raises(ExtractionError):
        index_source(1, str(f), None, embedder=fake_embedder, resolver=resolver, saver=saver)
    assert saver.calls == []


def test_page_numbers_are_kept(note, monkeypatch):
    monkeypatch.setattr(indexing, "extract_pages", lambda _p: [
        {"page": 2, "text": "Alpha text on page two."}, {"page": 5, "text": "Beta text on page five."},
    ])
    saver = Saver()
    run(note, saver)
    assert [c.page for c in saver.calls[0][1]] == [2, 5]


def test_delete_uses_the_upload_id():
    seen: list[str] = []
    assert delete_source(7, deleter=lambda i: seen.append(i) or 4) == {"deleted": 4}
    assert seen == ["upload-7"]
