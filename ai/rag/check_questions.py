"""Check expected keywords in the sources, or show context: python -m ai.rag.check_questions [source_id keyword]"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

DATA = Path("ai/data")
MAX_PER_PAGE = 3


def load_sources() -> dict[str, list[dict]]:
    sources = {}
    for path in (DATA / "sources" / "clean").glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        sources[data["id"]] = data["pages"]
    return sources


def show_context(source_id: str, keyword: str, width: int = 160) -> None:
    """Print the text around each match; source_id '*' searches every source."""
    sources = load_sources()
    ids = sorted(sources) if source_id == "*" else [source_id]
    for sid in ids:
        for page in sources[sid]:
            text, low = page["text"], page["text"].lower()
            start, shown = 0, 0
            while shown < MAX_PER_PAGE and (i := low.find(keyword.lower(), start)) != -1:
                snippet = text[max(0, i - width): i + len(keyword) + width].replace("\n", " ")
                print(f"{sid} p.{page['page']}: ...{snippet}...")
                start, shown = i + len(keyword), shown + 1

def check_all() -> None:
    sources = load_sources()
    questions = yaml.safe_load((DATA / "rag_questions.yaml").read_text(encoding="utf-8"))
    for q in questions:
        if not q["sources"]:
            print(f'{q["id"]:6} (refusal expected, no source to check)')
            continue
        for sid in q["sources"]:
            for kw in q["keywords"]:
                pages = [p["page"] for p in sources[sid] if kw.lower() in p["text"].lower()]
                print(f'{q["id"]:6} {sid:26} {kw!r:32} pages={pages or "NOT FOUND"}')


def main(args: list[str]) -> None:
    if len(args) >= 2:
        show_context(args[0], args[1])
    else:
        check_all()


if __name__ == "__main__":
    main(sys.argv[1:])
