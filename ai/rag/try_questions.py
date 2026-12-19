"""Live run and scoring of the A10 evaluation set.

python -m ai.rag.try_questions [id ...] [--once]
  --once  one run per question (no repeats): use it to check the setup before spending quota.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

import yaml

from .pipeline import answer_question_real
from .scoring import Outcome, score, summarize

DATA = Path(__file__).resolve().parent.parent / "data"
QUESTIONS = DATA / "rag_questions.yaml"
MANIFEST = DATA / "sources" / "manifest.yaml"
RESULTS = DATA / "eval_results.json"


def load_urls() -> dict[str, str]:
    entries = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    return {e["id"]: e["url"] for e in entries}


def setup_django() -> None:
    import django

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    django.setup()


def program_id_for(slug: str | None) -> int | None:
    """Slug in the YAML -> database id (ids differ between databases, slugs do not)."""
    if slug is None:
        return None
    from programs.models import Program

    return Program.objects.values_list("id", flat=True).get(slug=slug)


def show(q: dict[str, Any], run: int, result: dict[str, Any], o: Outcome) -> None:
    verdict = {True: "PASS", False: "FAIL", None: "limit"}[o.passed]
    flag = "" if o.contains is None else f"  contains={'yes' if o.contains else 'NO'}"
    print(f"\n=== {q['id']} run {run}  [{q['group']}/{q['lang']}]  {verdict}{flag}")
    print(f"Q: {q['q']}  (program: {q.get('program')})")
    print(f"found={result['found']}\nA: {result['answer']}")
    for c in result["citations"]:
        print(f"  - {c['source']} | p.{c['page']} | {c['url']}")


def pct(done: int, total: int) -> str:
    return f"{done}/{total} ({100 * done / total:.0f}%)" if total else "0/0"


def print_summary(runs: dict[str, list[Outcome]]) -> None:
    s = summarize(runs)
    hit, refusal, stable = s["hit"], s["refusal"], s["stable"]
    print("\n=== SUMMARY (the first run of each question decides)")
    print(f"hit-rate         {pct(*hit)}")
    for lang, counts in s["hit_by_lang"].items():
        print(f"  {lang}              {pct(*counts)}")
    print(f"refusal accuracy {pct(*refusal)}")
    print(f"stable on repeat {pct(*stable)}")
    reached = hit[0] * 100 >= 80 * hit[1] and refusal[0] == refusal[1]
    print(f"target (hit >= 80%, refusals 100%): {'reached' if reached else 'NOT reached'}")


def main(ids: list[str], once: bool) -> None:
    questions = [q for q in yaml.safe_load(QUESTIONS.read_text(encoding="utf-8")) if not ids or q["id"] in ids]
    setup_django()
    urls = load_urls()
    runs: dict[str, list[Outcome]] = {}
    log: list[dict[str, Any]] = []
    try:
        for q in questions:
            program_id = program_id_for(q.get("program"))
            for run in range(1, 1 + (1 if once else q.get("repeats", 1))):
                result = answer_question_real(q["q"], program_id)
                outcome = score(q, result, urls)
                runs.setdefault(q["id"], []).append(outcome)
                log.append({"id": q["id"], "run": run, "program": q.get("program"), "question": q["q"],
                            "passed": outcome.passed, "contains": outcome.contains, **result})
                show(q, run, result, outcome)
    except Exception as exc:  # e.g. the daily Gemini quota: keep what is already done
        print(f"\nSTOPPED: {type(exc).__name__}: {exc}")
    if runs:
        print_summary(runs)
        RESULTS.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nAnswers saved in {RESULTS} (for the manual faithfulness review)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    main(args.ids, args.once)
