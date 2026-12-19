"""Pure scoring of the A10 evaluation set: no network, no database, easy to test."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

Question = dict[str, Any]
Result = dict[str, Any]


@dataclass(frozen=True)
class Outcome:
    id: str
    group: str
    lang: str
    kind: str              # "hit" | "refusal" | "limit"
    passed: bool | None    # None for a limit: recorded, not counted
    found: bool
    contains: bool | None  # sanity flag from must_contain_any; None = nothing to check
    cited: tuple[str, ...]


def is_hit(citations: list[Result], expected_urls: set[str], pages: list[int]) -> bool:
    """A hit needs the expected source (by url) AND an accepted page in the same citation."""
    wanted = {str(p) for p in pages}
    return any(c.get("url") in expected_urls and str(c.get("page")) in wanted for c in citations)


def contains_any(answer: str, needles: list[str]) -> bool:
    low = answer.lower()
    return any(n.lower() in low for n in needles)


def score(question: Question, result: Result, urls_by_source: dict[str, str]) -> Outcome:
    found = bool(result["found"])
    if question.get("expect_refusal"):
        kind, passed = "refusal", not found
    elif question.get("scored", True) is False:
        kind, passed = "limit", None
    else:
        urls = {urls_by_source[s] for s in question["sources"]}
        kind, passed = "hit", found and is_hit(result["citations"], urls, question["pages"])
    needles = question.get("must_contain_any")
    contains = contains_any(result["answer"], needles) if needles and found else None
    cited = tuple(f'{c["source"]} p.{c["page"]}' for c in result["citations"])
    return Outcome(question["id"], question["group"], question["lang"], kind, passed, found, contains, cited)


def _count(outcomes: list[Outcome]) -> tuple[int, int]:
    return sum(bool(o.passed) for o in outcomes), len(outcomes)


def summarize(runs: dict[str, list[Outcome]]) -> dict[str, Any]:
    """runs: question id -> outcomes of its runs. The first run decides the metrics;
    'stable' counts repeated questions where every run gave the same verdict."""
    first = [outcomes[0] for outcomes in runs.values()]
    hits = [o for o in first if o.kind == "hit"]
    repeated = [outcomes for outcomes in runs.values() if len(outcomes) > 1]
    stable = [outcomes for outcomes in repeated if len({o.passed for o in outcomes}) == 1]
    return {
        "hit": _count(hits),
        "refusal": _count([o for o in first if o.kind == "refusal"]),
        "stable": (len(stable), len(repeated)),
        "hit_by_lang": {lang: _count([o for o in hits if o.lang == lang]) for lang in sorted({o.lang for o in hits})},
    }
