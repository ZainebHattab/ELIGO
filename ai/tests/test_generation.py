"""G6: generate_letter / generate_cv. Stub mode builds from templates; live mode is mocked."""
from datetime import date
from unittest.mock import patch

import pytest

from ai import generate_cv, generate_letter
from ai.generation import GENERATION_INPUT, NAME_PLACEHOLDER, generation_facts

PROFILE = {
    "date_of_birth": date(2002, 5, 1), "nationalities": ["TN"], "country_of_residence": "TN",
    "current_level": "bachelor", "year_of_study": 3, "field_of_study": "computer_science",
    "specialization": "Machine learning", "gpa_value": 15.25, "gpa_scale": 20, "class_rank_percentile": 10,
    "work_experience_months": 14, "previous_awards": ["daad_study_scholarship"], "interests": ["NLP", "robotics"],
    "target_degree_level": "master", "consent_ai_processing": True,
    "languages": [{"language": "en", "cefr_level": "C1", "certificate_type": "ielts", "certificate_score": 7.5,
                   "certificate_date": date(2025, 6, 1)}],
    "education_entries": [{"degree": "Licence in Computer Science", "institution": "TEK-UP", "year": 2026}],
    "display": {"current_level": "Bachelor", "field_of_study": "Computer science",
                "languages": {"en": "English"}, "certificate_type": {"ielts": "IELTS"},
                "previous_awards": {"daad_study_scholarship": "DAAD study scholarship"}},
}
PROGRAM = {"id": 4, "name": "Machine Learning (M.Sc.)", "institution": "University of Tübingen",
           "scheme_name": "DAAD study scholarships", "country": "DE", "language_of_instruction": "en"}


@pytest.fixture(autouse=True)
def stub_mode(monkeypatch):
    monkeypatch.setenv("GENERATION_MODE", "stub")


def test_letter_uses_profile_and_program_facts():
    text = generate_letter(PROFILE, PROGRAM)["text"]
    assert "Machine Learning (M.Sc.)" in text and "University of Tübingen" in text
    assert "DAAD study scholarships" in text
    assert "15.25/20" in text and "top 10% of the class" in text
    assert "14 months of professional experience" in text
    assert text.startswith("Dear Selection Committee,") and text.rstrip().endswith(NAME_PLACEHOLDER)


def test_letter_never_contains_identity_data():
    text = generate_letter(PROFILE, PROGRAM)["text"]
    assert "2002" not in text and "TN" not in text


def test_cv_sections_from_profile_only():
    sections = {s["title"]: s["lines"] for s in generate_cv(PROFILE, PROGRAM)["sections"]}
    assert list(sections)[:4] == ["Profile", "Education", "Languages", "Experience"]
    assert "Machine Learning (M.Sc.)" in sections["Profile"][0]
    assert "2026 - Licence in Computer Science, TEK-UP" in sections["Education"]
    assert sections["Languages"] == ["English: C1 (IELTS 7.5 2025) - language of instruction of this program"]
    assert sections["Experience"][0] == "1 year and 2 months of professional experience"
    assert sections["Awards and scholarships"] == ["DAAD study scholarship"]
    assert sections["Interests"] == ["NLP, robotics"]


def test_empty_profile_gives_placeholders_not_inventions():
    cv = generate_cv({}, {})
    text = str(cv) + generate_letter({}, {})["text"]
    assert "[your field of study]" in text and "[program name]" in text
    assert "Awards" not in str(cv)


def test_only_whitelisted_fields_can_leave():
    facts = generation_facts(PROFILE)
    assert set(facts) <= set(GENERATION_INPUT)
    assert not {"date_of_birth", "nationalities", "country_of_residence", "display"} & set(facts)


def test_live_mode_prompt_holds_no_identity_data(monkeypatch):
    monkeypatch.setenv("GENERATION_MODE", "live")
    with patch("ai.rag.llm.generate", return_value="Dear Selection Committee,\n\nBody.\n\nYours sincerely,") as llm:
        result = generate_letter(PROFILE, PROGRAM)
    prompt = llm.call_args.args[0]
    assert "2002-05-01" not in prompt and "nationalities" not in prompt
    assert "Machine Learning (M.Sc.)" in prompt
    assert result["text"].endswith(NAME_PLACEHOLDER)  # signature placeholder always present


def test_live_cv_replaces_only_the_summary(monkeypatch):
    monkeypatch.setenv("GENERATION_MODE", "live")
    with patch("ai.rag.llm.generate", return_value="A motivated student."):
        sections = generate_cv(PROFILE, PROGRAM)["sections"]
    assert sections[0] == {"title": "Profile", "lines": ["A motivated student."]}
    assert sections[1]["title"] == "Education"


def test_live_errors_propagate(monkeypatch):
    monkeypatch.setenv("GENERATION_MODE", "live")
    with patch("ai.rag.llm.generate", side_effect=TimeoutError), pytest.raises(TimeoutError):
        generate_letter(PROFILE, PROGRAM)


def test_rag_live_does_not_turn_generation_live(monkeypatch):
    monkeypatch.delenv("GENERATION_MODE", raising=False)
    monkeypatch.setenv("RAG_MODE", "live")
    with patch("ai.rag.llm.generate") as llm:
        generate_letter(PROFILE, PROGRAM)
    llm.assert_not_called()  # profile data never reaches the free-tier LLM by accident
