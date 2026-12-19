from __future__ import annotations

from types import SimpleNamespace

from ai.rag.prompt import build_prompt, strip_markers


def test_strip_markers_leaves_no_stray_punctuation() -> None:
    assert strip_markers("Il faut un superviseur, [1].") == "Il faut un superviseur."
    assert strip_markers("Il faut un superviseur [1] , puis un dossier [2].") == "Il faut un superviseur, puis un dossier."


def test_strip_markers_keeps_french_spacing_before_question_marks() -> None:
    assert strip_markers("Pourquoi [1] ?") == "Pourquoi ?"


def test_prompt_rules_complement_labels_and_plain_text() -> None:
    hit = SimpleNamespace(title="Some call", page=3, content="Some text")
    prompt = build_prompt("What is the limit?", [hit])
    assert "complement each other" in prompt
    assert "SAME fact" in prompt
    assert "never as 'the program' or 'the scheme' alone" in prompt
    assert "never LaTeX" in prompt

def test_prompt_asks_to_name_the_group_of_a_group_specific_rule() -> None:
    hit = SimpleNamespace(title="Some call", page=3, content="Some text")
    prompt = build_prompt("What is the limit?", [hit])
    assert "applies only to one group of applicants" in prompt
    assert "say which group" in prompt
