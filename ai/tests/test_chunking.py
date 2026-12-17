import pytest

from ai.rag.chunking import chunk_document, normalize, split_text,looks_like_toc

DOC = {"id": "demo", "pages": [
    {"page": 1, "text": "First sentence here. Second sentence follows. Third one ends. " * 20},
    {"page": 2, "text": "Required English ........ C1. Another sentence."},
    {"page": 3, "text": "   "},
]}


def test_pages_are_kept_and_empty_page_gives_no_chunk():
    pages = {c.page for c in chunk_document(DOC, 200, 40)}
    assert pages == {1, 2}


def test_chunks_respect_size():
    assert all(len(c.text) <= 200 for c in chunk_document(DOC, 200, 40))


def test_overlap_repeats_the_end_of_previous_chunk():
    chunks = split_text(DOC["pages"][0]["text"], 200, 60)
    assert any(chunks[i].split(". ")[-2] in chunks[i + 1] for i in range(len(chunks) - 1))


def test_leader_dots_removed():
    assert "...." not in normalize("Required English ........ C1")


def test_indexes_are_sequential():
    assert [c.index for c in chunk_document(DOC, 200, 40)] == list(range(len(chunk_document(DOC, 200, 40))))


def test_overlap_must_be_smaller_than_size():
    with pytest.raises(ValueError):
        split_text("abc", 10, 10)

def test_toc_chunk_is_detected_and_dropped():
    toc = "2. Eligibility 6 2.1. Eligible Sending Partners 6 2.2. Non-eligibility 8 2.3. Supervisor 9 " * 4
    assert looks_like_toc(toc)
    assert not looks_like_toc("The applicant must hold a bachelor degree and submit all documents by 15 January 2027. " * 3)
    doc = {"id": "d", "pages": [{"page": 2, "text": toc}, {"page": 3, "text": "A normal sentence about the supervisor."}]}
    assert [c.page for c in chunk_document(doc, 900, 150)] == [3]

def test_decoration_lines_are_removed():
    cleaned = normalize("############ TITLE ############ === AT A GLANCE === Required English ........ C1")
    assert "###" not in cleaned and "===" not in cleaned and "...." not in cleaned
    assert "TITLE" in cleaned and "C1" in cleaned