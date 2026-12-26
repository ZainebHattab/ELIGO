"""Letter and CV generation (Sprint 4, gate G6).

generate_cv()     -> {"sections": [{"title", "lines"}]}  facts from the profile only, nothing invented
generate_letter() -> {"text"}                             a first draft the student edits

Mode: GENERATION_MODE, "stub" by default, independent of RAG_MODE (see get_generation_mode).
  stub: both outputs are built from templates, no API call, no key needed.
  live: the letter body and the CV summary are written by the LLM from the same facts.

Privacy: only the fields in GENERATION_INPUT reach the LLM. Identity data (name, email, date of
birth, nationality, residence, status flags, past rejections) is never sent. Things the profile
does not hold stay as [bracketed placeholders] for the student to fill in.
The Django side must check profile["consent_ai_processing"] before calling (issue #9).
"""
from __future__ import annotations

import os
import re
from datetime import date

from .types import CvResult, CvSection, LetterResult

IS_STUB = False  # real output in both modes since Sprint 4

# The only profile fields used for generation (and the only ones an LLM can ever see).
GENERATION_INPUT = (
    "current_level", "year_of_study", "expected_graduation", "field_of_study", "subfield", "specialization",
    "highest_degree", "highest_degree_date", "gpa_value", "gpa_scale", "class_rank_percentile",
    "work_experience_months", "previous_awards", "interests", "target_degree_level",
    "languages", "education_entries",
)

NAME_PLACEHOLDER = "[Your full name]"
FREE_TEXT = {"interests", "specialization"}  # typed by the student: shown exactly as written


def get_generation_mode() -> str:
    # Independent of RAG_MODE on purpose: the assistant sends only public text, generation sends profile
    # facts. Turn it on only with a paid API key whose prompts are not used for training (tech_choices.md).
    mode = (os.environ.get("GENERATION_MODE") or "stub").strip().lower()
    if mode not in ("stub", "live"):
        raise ValueError(f"GENERATION_MODE must be 'stub' or 'live', got {mode!r}")
    return mode


# --- reading the profile ---------------------------------------------------------------------

def _humanize(code) -> str:
    return str(code).replace("_", " ").strip().capitalize()


def _label(profile: dict, field: str, value=None) -> str:
    """Display label: profile["display"][field] (sent by Django) or the humanized code."""
    value = profile.get(field) if value is None else value
    if value in (None, "", []):
        return ""
    if field in FREE_TEXT:
        return str(value).strip()
    display = (profile.get("display") or {}).get(field)
    if isinstance(display, dict):  # list fields: {code: label}
        return display.get(value, _humanize(value))
    return display or _humanize(value)


def _num(value) -> str:
    if value is None:
        return ""
    text = f"{float(value):.2f}".rstrip("0").rstrip(".")
    return text


def _date(value, fmt: str = "%B %Y") -> str:
    if not value:
        return ""
    if isinstance(value, str):
        try:
            value = date.fromisoformat(value[:10])
        except ValueError:
            return value
    return value.strftime(fmt)


def _short(label: str) -> str:
    """'Engineering cycle (cycle ingénieur)' -> 'Engineering cycle', for use inside a sentence."""
    return re.sub(r"\s*\(.*?\)", "", label).strip()


def _in_sentence(label: str) -> str:
    """Lower-case the first letter unless it starts an acronym ('Data science' -> 'data science', 'AI' stays)."""
    return label[0].lower() + label[1:] if len(label) > 1 and label[1].islower() else label


def _field_phrase(profile: dict) -> str:
    """The most precise description the student gave: specialization, else subfield, else field."""
    if profile.get("specialization"):
        return _in_sentence(str(profile["specialization"]).strip())
    if profile.get("subfield") and profile["subfield"] != "not_applicable":
        return _in_sentence(_short(_label(profile, "subfield")))
    field = _short(_label(profile, "field_of_study"))
    return _in_sentence(field) if field else "[your field of study]"


def _gpa_line(profile: dict) -> str:
    gpa, scale = profile.get("gpa_value"), profile.get("gpa_scale")
    if gpa is None:
        return ""
    line = f"GPA: {_num(gpa)}/{_num(scale)}" if scale else f"GPA: {_num(gpa)}"
    rank = profile.get("class_rank_percentile")
    if rank is not None:
        line += f", top {_num(rank)}% of the class"
    return line


def _program_bits(program: dict) -> dict:
    return {
        "name": program.get("name") or "[program name]",
        "institution": program.get("institution") or "[host institution]",
        "scheme": program.get("scheme_name") or "",
        "country": program.get("country_name") or program.get("country") or "",
        "language": program.get("language_of_instruction") or "",
    }


def generation_facts(profile: dict) -> dict:
    """The whitelisted part of the profile, the only data that may leave ELIGO."""
    return {k: profile.get(k) for k in GENERATION_INPUT if profile.get(k) not in (None, "", [])}

_LEVEL_WORDS = {"Master": "master's", "PhD": "PhD"}


def _level_word(level: str) -> str:
    """'Master' -> "master's"; 'PhD' keeps its capitals."""
    return _LEVEL_WORDS.get(level, level.lower())
# --- CV ----------------------------------------------------------------------------------------

def _summary_line(profile: dict, program: dict) -> str:
    p = _program_bits(program)
    level = _short(_label(profile, "current_level"))
    word = _level_word(level)
    who = f"{word[:1].upper()}{word[1:]} student" if level and profile.get("current_level") != "none" else "Graduate"
    line = f"{who} in {_field_phrase(profile)}"
    if profile.get("year_of_study"):
        line += f", year {profile['year_of_study']}"
    line += f". Applying to {p['name']}"
    if p["institution"] != "[host institution]":
        line += f" at {p['institution']}"
    if p["scheme"]:
        line += f" ({p['scheme']})"
    return line + "."


def _cv_sections(profile: dict, program: dict) -> list[CvSection]:
    sections: list[CvSection] = [{"title": "Profile", "lines": [_summary_line(profile, program)]}]

    education: list[str] = []
    if profile.get("current_level") and profile.get("current_level") != "none":
        current = f"Current: {_short(_label(profile, 'current_level'))} in {_field_phrase(profile)}"
        if profile.get("expected_graduation"):
            current += f", expected graduation {_date(profile['expected_graduation'])}"
        education.append(current)
    for entry in profile.get("education_entries") or []:
        education.append(f"{entry.get('year', '')} - {entry.get('degree', '')}, {entry.get('institution', '')}".strip(" -,"))
    if not profile.get("education_entries") and profile.get("highest_degree"):
        degree = f"{_short(_label(profile, 'highest_degree'))} degree"
        if profile.get("highest_degree_date"):
            degree += f", {_date(profile['highest_degree_date'])}"
        education.append(degree + ", [institution]")
    if gpa := _gpa_line(profile):
        education.append(gpa)
    sections.append({"title": "Education", "lines": education or ["[Your degrees, institutions and years]"]})

    teaching = program.get("language_of_instruction")
    languages = []
    for skill in profile.get("languages") or []:
        line = f"{_label(profile, 'languages', skill.get('language'))}: {skill.get('cefr_level') or '[level]'}"
        if skill.get("certificate_type"):
            cert = _label(profile, "certificate_type", skill["certificate_type"])
            extra = " ".join(x for x in (cert, _num(skill.get("certificate_score")), _date(skill.get("certificate_date"), "%Y")) if x)
            line += f" ({extra})"
        if teaching and skill.get("language") == teaching:
            line += " - language of instruction of this program"
        languages.append(line)
    sections.append({"title": "Languages", "lines": languages or ["[Languages and levels, with certificates]"]})

    months = profile.get("work_experience_months")
    experience = []
    if months:
        years, rest = divmod(int(months), 12)
        span = " and ".join(x for x in (f"{years} year{'s' * (years > 1)}" if years else "", f"{rest} month{'s' * (rest > 1)}" if rest else "") if x)
        experience.append(f"{span} of professional experience")
    experience.append("[Role, organisation, dates and one result for each position or internship]")
    sections.append({"title": "Experience", "lines": experience})

    awards = [_label(profile, "previous_awards", a) for a in profile.get("previous_awards") or []]
    if awards:
        sections.append({"title": "Awards and scholarships", "lines": awards})

    interests = [_label(profile, "interests", i) for i in profile.get("interests") or []]
    if interests:
        sections.append({"title": "Interests", "lines": [", ".join(interests)]})
    return sections


def generate_cv(profile: dict, program: dict) -> CvResult:
    """CV sections tailored to one program. Every line comes from the profile or is a [placeholder]."""
    sections = _cv_sections(profile, program)
    if get_generation_mode() == "live":
        summary = _llm(_cv_summary_prompt(profile, program))
        if summary:
            sections[0]["lines"] = [summary]
    return {"sections": sections}


# --- letter ------------------------------------------------------------------------------------

def _template_letter(profile: dict, program: dict) -> str:
    p = _program_bits(program)
    field = _field_phrase(profile)
    level = _short(_label(profile, "current_level"))
    target = {"master": "master's program", "phd": "doctoral program", "internship": "internship"}.get(
        profile.get("target_degree_level") or "", "program")
    langs = [s for s in profile.get("languages") or [] if p["language"] and s.get("language") == p["language"]]
    interests = [_label(profile, "interests", i) for i in profile.get("interests") or []]
    awards = [_label(profile, "previous_awards", a) for a in profile.get("previous_awards") or []]

    if level and profile.get("current_level") != "none":
        article = "an" if level[0].lower() in "aeiou" else "a"
        intro_who = f"{article} {_level_word(level)} student in {field}"
    else:
        intro_who = f"a graduate in {field}"
    funding = f", and for funding under {p['scheme']}" if p["scheme"] else ""
    paragraphs = [
        "Dear Selection Committee,",
        f"I am {intro_who}, and I am writing to apply for {p['name']} at {p['institution']}{funding}. "
        f"This {target} is the next step I have been preparing for, and it matches both my academic background and my plans.",
    ]

    record = []
    if gpa := _gpa_line(profile):
        record.append(gpa.replace("GPA:", "a GPA of"))
    if awards:
        record.append("the " + " and ".join(awards))
    record_sentence = f" My results so far include {', '.join(record)}." if record else ""
    paragraphs.append(
        f"During my studies in {field}, I built a solid foundation in [two or three courses or skills most relevant to this program]."
        f"{record_sentence} The project I am most proud of is [project: what you did, the tools you used, and the result], "
        "which showed me how much I want to go further in this field."
    )

    months = profile.get("work_experience_months")
    if months:
        paragraphs.append(
            f"I have also gained {int(months)} months of professional experience, notably [role and organisation], "
            "where I learned [what you learned that you will bring to the program]."
        )

    interest_sentence = f" My interests include {', '.join(interests[:3])}." if interests else ""
    lang_sentence = ""
    if langs:
        lang_sentence = f" My level in the language of instruction is {langs[0].get('cefr_level') or '[level]'}."
    paragraphs.append(
        f"I chose {p['name']} because of [the courses, labs or research groups that attract you]."
        f"{interest_sentence}{lang_sentence} "
        "After the program, I plan to [your career goal], and I want to contribute to [a sector or community you care about]."
    )
    paragraphs.append(
        "Thank you for considering my application. I would be glad to provide any further information.\n\n"
        f"Yours sincerely,\n{NAME_PLACEHOLDER}"
    )
    return "\n\n".join(paragraphs)

def generate_letter(profile: dict, program: dict) -> LetterResult:
    """A motivation letter draft for one program, to be edited by the student."""
    if get_generation_mode() == "live":
        text = _llm(_letter_prompt(profile, program), max_tokens=1200)
        if text:
            if NAME_PLACEHOLDER not in text:
                text = text.rstrip() + f"\n{NAME_PLACEHOLDER}"
            return {"text": text}
    return {"text": _template_letter(profile, program)}


# --- LLM prompts (live mode) -------------------------------------------------------------------

_RULES = (
    "Rules:\n"
    "- Use ONLY the facts below. Never invent grades, awards, employers, projects, dates or names.\n"
    "- When a detail is needed but not given, write a short placeholder in square brackets, e.g. [project you led].\n"
    "- Plain text, no markdown, no headings.\n"
)


def _facts_text(profile: dict, program: dict) -> str:
    facts = generation_facts(profile)
    lines = [f"- {k}: {v}" for k, v in facts.items() if k not in ("languages", "education_entries")]
    for e in facts.get("education_entries", []):
        lines.append(f"- degree: {e.get('degree')} at {e.get('institution')} ({e.get('year')})")
    for s in facts.get("languages", []):
        lines.append(f"- language: {s.get('language')} {s.get('cefr_level')} {s.get('certificate_type') or ''} {s.get('certificate_score') or ''}".rstrip())
    p = _program_bits(program)
    lines.append(f"- target program: {p['name']} at {p['institution']} ({p['scheme'] or 'no scheme'}), country {p['country']}, language {p['language'] or 'unknown'}")
    return "\n".join(lines)


def _letter_prompt(profile: dict, program: dict) -> str:
    return (
        "Write a motivation letter (300 to 400 words, English) from a student applying to the program below. "
        "Sincere and specific, no clichés. Start with 'Dear Selection Committee,' and end with "
        f"'Yours sincerely,' followed by {NAME_PLACEHOLDER} on its own line.\n"
        + _RULES + "\nFacts:\n" + _facts_text(profile, program)
    )


def _cv_summary_prompt(profile: dict, program: dict) -> str:
    return (
        "Write a two-sentence profile summary for the top of a CV, tailored to the program below, "
        "in the third person without a name.\n" + _RULES + "\nFacts:\n" + _facts_text(profile, program)
    )


def _llm(prompt: str, max_tokens: int = 300) -> str:
    """One LLM call; errors propagate so the page can show a friendly message."""
    from .rag.llm import generate

    return generate(prompt, temperature=0.4, max_output_tokens=max_tokens)
