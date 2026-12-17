"""Check that each expected keyword exists in the expected sources (and show the pages)."""
from __future__ import annotations

import json
from pathlib import Path

import yaml

DATA = Path("ai/data")


def load_sources() -> dict[str, list[dict]]:
    sources = {}
    for path in (DATA / "sources" / "clean").glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        sources[data["id"]] = data["pages"]
    return sources


def main() -> None:
    sources = load_sources()
    questions = yaml.safe_load((DATA / "rag_test_questions.yaml").read_text(encoding="utf-8"))
    for q in questions:
        for sid in q["sources"]:
            for kw in q["keywords"]:
                pages = [p["page"] for p in sources[sid] if kw.lower() in p["text"].lower()]
                print(f'{q["id"]:6} {sid:26} {kw!r:32} pages={pages or "NOT FOUND"}')


if __name__ == "__main__":
    main()