from __future__ import annotations

import json
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "data" / "sources" / "clean" / "sh_call_phd_2027_28.json"


def page_22() -> str:
    pages = json.loads(SOURCE.read_text(encoding="utf-8"))["pages"]
    return next(p["text"] for p in pages if p["page"] == 22)


def test_page_22_scope_note_comes_before_the_supervisor_sentence() -> None:
    text = page_22()
    assert "Ukrainian citizens" in text
    assert text.index("Ukrainian citizens") < text.index("does not need to be submitted")


def test_page_22_original_sentence_is_untouched() -> None:
    assert "The statement of the supervisor does not need to be submitted." in page_22()
