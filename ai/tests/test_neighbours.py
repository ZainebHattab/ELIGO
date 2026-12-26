from ai.rag.retrieval import Hit, with_neighbours


def _row(index: int) -> dict:
    return {"source_id": "s", "title": "T", "page": 1, "url": "u",
            "date_checked": None, "content": f"c{index}", "chunk_index": index}


def test_adds_neighbours_in_document_order_without_duplicates() -> None:
    hits = [Hit(**_row(3), score=0.9), Hit(**_row(2), score=0.8)]
    result = with_neighbours(hits, lambda _, indexes: [_row(i) for i in indexes])
    assert [h.chunk_index for h in result] == [1, 2, 3, 4]


def test_no_hits_stays_empty() -> None:
    assert with_neighbours([], lambda _, indexes: []) == []