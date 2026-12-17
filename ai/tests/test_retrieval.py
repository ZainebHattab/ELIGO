import pytest

from ai.rag.embeddings import EMBEDDING_DIM
from ai.rag.retrieval import Hit, filter_hits
from ai.rag.store import connect, ensure_schema, search
from ai.rag.chunking import Chunk 
from ai.rag.store import indexed_source_ids, replace_source

def _row(score: float, source: str = "s") -> dict:
    return {"source_id": source, "title": "T", "page": 1, "url": "u", "date_checked": None,
            "content": "c", "score": score}


def test_filter_hits_drops_below_threshold_and_sorts():
    hits = filter_hits([_row(0.5), _row(0.9), _row(0.7)], min_score=0.6, k=5)
    assert [h.score for h in hits] == [0.9, 0.7]
    assert all(isinstance(h, Hit) for h in hits)


def test_filter_hits_returns_nothing_when_all_below_threshold():
    assert filter_hits([_row(0.3), _row(0.4)], min_score=0.6, k=5) == []


def test_filter_hits_respects_k():
    assert len(filter_hits([_row(0.9)] * 10, min_score=0.0, k=3)) == 3


class _Rollback(Exception):
    pass


def test_program_filter_in_database():
    vector = [1.0] + [0.0] * (EMBEDDING_DIM - 1)
    rows = [  # source_id, program_slugs, scheme_slug
        ("zz_prog", ["prg-zz1"], "zz"),
        ("zz_other", ["prg-zz2"], "zz"),
        ("zz_scheme", [], "zz"),
        ("zz_foreign", [], "other"),
    ]
    with connect() as conn:
        ensure_schema(conn)
        with pytest.raises(_Rollback), conn.transaction():
            for source, slugs, scheme in rows:
                conn.execute(
                    "INSERT INTO rag_chunk (source_id, chunk_index, title, page, url, scheme_slug,"
                    " program_slugs, content, embedding) VALUES (%s, 0, 't', 1, 'u', %s, %s, 'c', %s::vector)",
                    (source, scheme, slugs, str(vector)),
                )

            def found(program: str | None, scheme: str | None) -> set[str]:
                result = search(conn, vector, 100, program, scheme)
                return {r["source_id"] for r in result if r["source_id"].startswith("zz_")}

            assert found(None, None) == {"zz_prog", "zz_other", "zz_scheme", "zz_foreign"}
            assert found("prg-zz1", "zz") == {"zz_prog", "zz_scheme"}
            assert found("prg-unknown", "nothing") == set()
            raise _Rollback

def test_indexed_rows_survive_closing_the_connection():
    vector = [1.0] + [0.0] * (EMBEDDING_DIM - 1)
    doc = {"id": "zz_commit", "title": "t", "url": "u", "scheme_slug": "zz", "program_slugs": []}
    with connect() as conn:
        ensure_schema(conn)
        replace_source(conn, doc, [Chunk("zz_commit", 1, 0, "text")], [vector])
    try:
        with connect() as conn:  # a brand-new connection must see the row
            assert "zz_commit" in indexed_source_ids(conn)
    finally:
        with connect() as conn:
            conn.execute("DELETE FROM rag_chunk WHERE source_id = 'zz_commit'")