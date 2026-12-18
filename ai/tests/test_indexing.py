"""A9 / G5: index one uploaded source. No network: embed and store are fakes."""
from pathlib import Path

import pytest

from ai.rag import index_source
from ai.rag.indexing import IndexingError, build_doc, extract_pages, run_index, source_index_id

SOURCES = Path(__file__).resolve().parent.parent / "data" / "sources"
TEXT = "The application deadline is 15 January 2027. Applicants must hold a bachelor degree. " * 30


def test_text_file_is_one_page(tmp_path):
    f = tmp_path / "guide.txt"
    f.write_text(TEXT, encoding="utf-8")
    pages = extract_pages(f)
    assert len(pages) == 1 and pages[0]["page"] == 1 and "15 January 2027" in pages[0]["text"]


def test_real_pdf_keeps_page_numbers():
    pages = extract_pages(SOURCES / "sh_call_ba_ma_2027_28.pdf")
    assert len(pages) > 1
    assert [p["page"] for p in pages] == list(range(1, len(pages) + 1))


@pytest.mark.parametrize("name,content", [("x.docx", b"PK"), ("x", b"text")])
def test_unsupported_type(tmp_path, name, content):
    f = tmp_path / name
    f.write_bytes(content)
    with pytest.raises(IndexingError, match="Unsupported"):
        extract_pages(f)


def test_file_without_text(tmp_path):
    f = tmp_path / "empty.txt"
    f.write_text("   \n", encoding="utf-8")
    with pytest.raises(IndexingError, match="No text"):
        extract_pages(f)


def test_broken_pdf(tmp_path):
    f = tmp_path / "broken.pdf"
    f.write_bytes(b"%PDF-1.4 this is not a pdf body")
    with pytest.raises(IndexingError):
        extract_pages(f)


def test_doc_shape_matches_the_prepared_sources(tmp_path):
    f = tmp_path / "eiffel_note.txt"
    f.write_text(TEXT, encoding="utf-8")
    doc = build_doc(7, f, url="https://example.org", scheme_slug="campus_france_eiffel", program_slug="PRG-E01")
    assert doc["id"] == source_index_id(7) == "upload-7"
    assert doc["title"] == "eiffel note"
    assert doc["program_slugs"] == ["prg-e01"]
    assert doc["scheme_slug"] == "campus_france_eiffel"
    assert set(doc) >= {"id", "title", "url", "date_checked", "pages"}


def test_live_run_embeds_every_chunk_and_stores_once(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text(TEXT, encoding="utf-8")
    doc = build_doc(1, f, title="Guide")
    stored = []
    result = run_index(doc, embed=lambda texts: [[0.1] * 3 for _ in texts], store=lambda d, c, v: stored.append((d, c, v)))
    assert result["stored"] is True and result["chunks"] > 1
    [(d, chunks, vectors)] = stored
    assert d is doc and len(chunks) == len(vectors) == result["chunks"]
    assert all(c.source_id == "upload-1" for c in chunks)


def test_stub_mode_checks_and_chunks_without_storing(tmp_path, monkeypatch):
    monkeypatch.setenv("RAG_MODE", "stub")
    f = tmp_path / "a.txt"
    f.write_text(TEXT, encoding="utf-8")
    result = index_source(3, str(f), title="Guide")
    assert result["stored"] is False and result["chunks"] > 0
