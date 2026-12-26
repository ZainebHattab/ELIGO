import pytest

from ai.generation import generate_letter


def test_letter_claims_only_what_the_profile_says(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GENERATION_MODE", "stub")
    profile = {"current_level": "master", "interests": ["AI"]}
    program = {"name": "PhD in CS", "institution": "Szeged", "scheme_name": "Stipendium Hungaricum"}
    text = generate_letter(profile, program)["text"]
    assert "a master's student" in text
    assert "My interests include AI." in text
    assert "what it offers" not in text
    assert "with the support of" not in text