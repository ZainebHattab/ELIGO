"""Calls ai.generate_letter / ai.generate_cv for one student and one program (issues #26, #27, #9)."""
import logging

from ai import generate_cv, generate_letter
from profiles import choices as c
from profiles.models import Profile
from profiles.services import profile_to_dict
from programs.models import Program
from programs.services import build_program_dict

from .models import GeneratedDocument

log = logging.getLogger(__name__)

PLACEHOLDER_NAME = "[Your full name]"

# Human labels sent with the profile so the AI writes "Computer science", not "computer_science".
_DISPLAY = {
    "current_level": c.CURRENT_LEVEL, "field_of_study": c.FIELD_OF_STUDY, "subfield": c.SUBFIELD,
    "highest_degree": c.DEGREE_LEVEL, "target_degree_level": c.TARGET_DEGREE_LEVEL,
}
_DISPLAY_LISTS = {
    "languages": c.LANGUAGE, "certificate_type": c.CERTIFICATE_TYPE, "previous_awards": c.PREVIOUS_AWARDS,
}


class ConsentRequired(Exception):
    """The student has not ticked "I agree that my profile data is processed by AI features"."""


class GenerationUnavailable(Exception):
    """The AI call failed or timed out. The message is safe to show."""


def generation_profile(profile: Profile) -> dict:
    data = profile_to_dict(profile)
    display = {f: dict(choices).get(data.get(f)) for f, choices in _DISPLAY.items() if data.get(f)}
    display.update({f: dict(choices) for f, choices in _DISPLAY_LISTS.items()})
    display["interests"] = {i: i for i in data.get("interests") or []}
    data["display"] = display
    return data


def generation_program(program: Program) -> dict:
    data = build_program_dict(program)
    data.update({
        "institution": program.institution,
        "scheme_name": program.scheme.name,
        "country_name": dict(c.COUNTRY).get(program.country, program.country),
        "source_url": program.source_url,
    })
    return data


def has_ai_consent(user) -> bool:
    return Profile.objects.filter(user=user, consent_ai_processing=True).exists()


def default_heading(user) -> str:
    return user.get_full_name() or PLACEHOLDER_NAME


def create_document(user, program: Program, kind: str) -> GeneratedDocument:
    """Generate and save a letter or CV. Raises ConsentRequired or GenerationUnavailable."""
    if kind not in GeneratedDocument.Kind.values:
        raise ValueError(f"Unknown document kind: {kind!r}")
    profile = Profile.objects.filter(user=user).first()
    if profile is None or not profile.consent_ai_processing:
        raise ConsentRequired
    profile_data, program_data = generation_profile(profile), generation_program(program)
    try:
        if kind == GeneratedDocument.Kind.LETTER:
            result = generate_letter(profile_data, program_data)
            heading = default_heading(user)
            fields = {"text": result["text"].replace(PLACEHOLDER_NAME, heading) if heading != PLACEHOLDER_NAME else result["text"]}
        else:
            result = generate_cv(profile_data, program_data)
            fields = {"sections": result["sections"]}
    except Exception as exc:  # provider error, timeout, bad key: never a stack trace for the student
        log.exception("Generation failed (%s, program %s)", kind, program.pk)
        raise GenerationUnavailable from exc
    return GeneratedDocument.objects.create(user=user, program=program, kind=kind, heading=default_heading(user), **fields)


def sections_from_post(titles: list[str], bodies: list[str]) -> list[dict]:
    """Edited CV form -> sections. A section with an empty title and body is dropped."""
    sections = []
    for title, body in zip(titles, bodies, strict=False):
        title = title.strip()[:100]
        lines = [line.strip() for line in body.splitlines() if line.strip()]
        if title or lines:
            sections.append({"title": title or "Section", "lines": lines})
    return sections


def render_pdf(document: GeneratedDocument) -> bytes:
    """The letter or CV as a PDF (WeasyPrint)."""
    from django.template.loader import render_to_string
    from weasyprint import HTML

    html = render_to_string("generation/pdf.html", {"doc": document, "email": document.user.email})
    return HTML(string=html).write_pdf()
