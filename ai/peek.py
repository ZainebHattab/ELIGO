"""Print the start of every page of a cleaned source, or the lines containing a word."""
import json
import sys
from pathlib import Path

CLEAN = Path(__file__).parent / "data" / "sources" / "clean"


def main(source_id: str, word: str | None = None) -> None:
    doc = next(
        d for d in (json.loads(p.read_text(encoding="utf-8")) for p in CLEAN.glob("*.json"))
        if d["id"] == source_id
    )
    for page in doc["pages"]:
        text = " ".join(page["text"].split())
        if word is None:
            print(f"--- p.{page['page']} ({len(text)} chars)\n{text[:700]}\n")
        elif word.lower() in text.lower():
            i = text.lower().find(word.lower())
            print(f"p.{page['page']}: ...{text[max(0, i - 100): i + 200]}...")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)