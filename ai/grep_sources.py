"""Search words in the cleaned source files.

Usage: python -m ai.grep_sources SOURCE_ID WORD [WORD ...]
"""
import argparse
import json
from pathlib import Path

CLEAN_DIR = Path(__file__).parent / "data" / "sources" / "clean"


def load_pages(source_id: str) -> list[dict]:
    path = CLEAN_DIR / f"{source_id}.json"
    if not path.exists():
        raise SystemExit(f"Unknown source id: {source_id}")
    return json.loads(path.read_text(encoding="utf-8"))["pages"]


def find_snippets(pages: list[dict], word: str, width: int = 160) -> list[tuple[int, str]]:
    results: list[tuple[int, str]] = []
    for page in pages:
        text = " ".join(page["text"].split())
        position = text.lower().find(word.lower())
        if position >= 0:
            start = max(0, position - width // 2)
            results.append((page["page"], text[start: position + width]))
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source_id")
    parser.add_argument("words", nargs="+")
    args = parser.parse_args()

    pages = load_pages(args.source_id)
    for word in args.words:
        print(f"\n--- '{word}'")
        for page_number, snippet in find_snippets(pages, word):
            print(f"  p.{page_number}: ...{snippet}...")


if __name__ == "__main__":
    main()