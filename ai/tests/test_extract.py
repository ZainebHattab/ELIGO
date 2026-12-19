from __future__ import annotations

import pytest
from pypdf import PdfWriter

from ai.rag import extract
from ai.rag.extract import ExtractionError, extract_pages


class _FakePage:
    def __init__(self, text: str | None) -> None:
        self._text = text

    def extract_text(self) -> str | None:
        return self._text


def _fake_reader(texts: list[str | None], encrypted: bool = False):
    class FakeReader:
        def __init__(self, _path) -> None:
            self.pages = [_FakePage(t) for t in texts]
            self.is_encrypted = encrypted

    return FakeReader


def test_txt_is_one_page(tmp_path):
    f = tmp_path / "note.txt"
    f.write_text("Hello deadline", encoding="utf-8")
    assert extract_pages(f) == [{"page": 1, "text": "Hello deadline"}]


def test_txt_with_bom_is_read(tmp_path):
    f = tmp_path / "note.txt"
    f.write_bytes(b"\xef\xbb\xbfBonjour")
    assert extract_pages(f)[0]["text"] == "Bonjour"


def test_txt_not_utf8_is_rejected(tmp_path):
    f = tmp_path / "note.txt"
    f.write_bytes(b"\xff\xfe\x00bad\x81")
    with pytest.raises(ExtractionError, match="UTF-8"):
        extract_pages(f)


def test_empty_txt_is_rejected(tmp_path):
    f = tmp_path / "empty.txt"
    f.write_text("   \n ", encoding="utf-8")
    with pytest.raises(ExtractionError, match="No text"):
        extract_pages(f)


def test_unknown_extension_is_rejected(tmp_path):
    f = tmp_path / "a.docx"
    f.write_bytes(b"x")
    with pytest.raises(ExtractionError, match="not allowed"):
        extract_pages(f)


def test_pdf_keeps_real_page_numbers(tmp_path, monkeypatch):
    f = tmp_path / "a.pdf"
    f.write_bytes(b"x")
    monkeypatch.setattr(extract, "PdfReader", _fake_reader(["page one", "", None, "page four"]))
    assert extract_pages(f) == [{"page": 1, "text": "page one"}, {"page": 4, "text": "page four"}]


def test_pdf_without_text_is_rejected(tmp_path):
    f = tmp_path / "blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    with f.open("wb") as out:
        writer.write(out)
    with pytest.raises(ExtractionError, match="No text"):
        extract_pages(f)


def test_encrypted_pdf_is_rejected(tmp_path, monkeypatch):
    f = tmp_path / "a.pdf"
    f.write_bytes(b"x")
    monkeypatch.setattr(extract, "PdfReader", _fake_reader(["secret"], encrypted=True))
    with pytest.raises(ExtractionError, match="password"):
        extract_pages(f)


def test_corrupt_pdf_is_rejected(tmp_path):
    f = tmp_path / "bad.pdf"
    f.write_bytes(b"this is not a pdf")
    with pytest.raises(ExtractionError, match="corrupt"):
        extract_pages(f)
