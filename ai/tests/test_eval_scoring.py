from __future__ import annotations

from pathlib import Path

import yaml

from ai.rag.scoring import Outcome, contains_any, is_hit, score, summarize

URLS = {"s1": "https://a", "s2": "https://b"}
Q_HIT = {"id": "x", "group": "g", "lang": "en", "q": "?", "sources": ["s1"], "pages": [3, 7], "must_contain_any": ["29"]}
DATA = Path(__file__).resolve().parents[1] / "data"


def cite(url: str, page: object) -> dict:
    return {"source": "S (checked 2026-12-15)", "page": page, "url": url, "snippet": ""}


def result(found: bool = True, answer: str = "29 years", citations: list | None = None) -> dict:
    return {"answer": answer, "citations": citations or [], "found": found}


def outcome(qid: str, kind: str, passed: bool | None, lang: str = "en") -> Outcome:
    return Outcome(qid, "g", lang, kind, passed, True, None, ())


def test_is_hit_needs_url_and_page_together() -> None:
    cites = [cite("https://a", 4), cite("https://b", 3)]
    assert not is_hit(cites, {"https://a"}, [3, 7])
    assert is_hit([cite("https://a", 7)], {"https://a"}, [3, 7])


def test_page_given_as_string_still_matches() -> None:
    assert is_hit([cite("https://a", "3")], {"https://a"}, [3])


def test_hit_passes_on_right_source_and_page() -> None:
    assert score(Q_HIT, result(citations=[cite("https://a", 3)]), URLS).passed is True


def test_hit_fails_on_wrong_page_or_other_source_or_refusal() -> None:
    assert score(Q_HIT, result(citations=[cite("https://a", 4)]), URLS).passed is False
    assert score(Q_HIT, result(citations=[cite("https://b", 3)]), URLS).passed is False
    assert score(Q_HIT, result(found=False), URLS).passed is False


def test_refusal_passes_only_when_not_found() -> None:
    q = {"id": "r", "group": "refusal", "lang": "en", "q": "?", "sources": [], "expect_refusal": True}
    assert score(q, result(found=False), URLS).passed is True
    assert score(q, result(found=True, citations=[cite("https://a", 1)]), URLS).passed is False


def test_limit_is_recorded_but_not_scored() -> None:
    q = {"id": "t5", "group": "deadlines", "lang": "en", "q": "?", "sources": [], "scored": False}
    assert score(q, result(), URLS).passed is None
    assert score(q, result(), URLS).kind == "limit"


def test_contains_flag() -> None:
    cites = [cite("https://a", 3)]
    assert score(Q_HIT, result(answer="The limit is 29.", citations=cites), URLS).contains is True
    assert score(Q_HIT, result(answer="No idea", citations=cites), URLS).contains is False
    assert score(Q_HIT, result(found=False), URLS).contains is None
    assert contains_any("15 JANVIER 2027", ["15 janvier 2027"])


def test_summarize_first_run_decides_and_stability_is_separate() -> None:
    runs = {
        "a": [outcome("a", "hit", True), outcome("a", "hit", False)],
        "b": [outcome("b", "hit", False, "fr")],
        "c": [outcome("c", "refusal", True)],
        "d": [outcome("d", "limit", None)],
    }
    s = summarize(runs)
    assert s["hit"] == (1, 2)
    assert s["refusal"] == (1, 1)
    assert s["stable"] == (0, 1)
    assert s["hit_by_lang"] == {"en": (1, 1), "fr": (0, 1)}


def test_question_file_is_consistent() -> None:
    questions = yaml.safe_load((DATA / "rag_questions.yaml").read_text(encoding="utf-8"))
    manifest = {e["id"] for e in yaml.safe_load((DATA / "sources" / "manifest.yaml").read_text(encoding="utf-8"))}
    ids = [q["id"] for q in questions]
    assert len(ids) == len(set(ids)) == 19
    for q in questions:
        assert q["lang"] in {"en", "fr"}, q["id"]
        assert q.get("program") is None or q["program"].startswith("prg-"), q["id"]
        if q.get("expect_refusal") or q.get("scored") is False:
            assert not q["sources"], q["id"]
        else:
            assert q["sources"] and set(q["sources"]) <= manifest, q["id"]
            assert q["pages"] and all(isinstance(p, int) for p in q["pages"]), q["id"]
