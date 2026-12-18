from __future__ import annotations

from datetime import date
from typing import Any

from django.db.models import Q

from .models import EligibilityCriterion, Program

CHECK = "Check the official page before preparing."


def _fmt(d: date) -> str:
    return f"{d.day} {d.strftime('%B %Y')}"

def next_deadline(program: Program, today: date | None = None) -> date | None:
    """The date a student must beat, or None when there is nothing to count down to.

    Only an open cycle has one: it is the earliest of deadline and host_deadline,
    or the next round on or after today when deadline_rounds is set.
    """
    today = today or date.today()
    if program.cycle_status(today) != "open":
        return None
    if program.deadline_rounds:
        candidates = [date.fromisoformat(d) for d in program.deadline_rounds]
        candidates = [d for d in candidates if d >= today]
    else:
        candidates = [d for d in (program.deadline, program.host_deadline) if d]
    return min(candidates) if candidates else None

def cycle_message(program: Program, today: date | None = None) -> str:
    """One line shown next to the cycle status (dictionary v0.6, changes 42 and 43)."""
    today = today or date.today()
    status = program.cycle_status(today)
    estimated = program.deadline_basis == "estimated"

    if status == "upcoming":
        text = f"The call opens around {_fmt(program.opening_date)}."
        return f"{text} {CHECK}" if estimated else text

    if status == "open":
        nxt = next_deadline(program, today)
        if nxt is None:
            return "Applications are open."
        if estimated:
            return f"The deadline is expected around {_fmt(nxt)}, based on this year. {CHECK}"
        return f"Apply before {_fmt(nxt)}."

    if status == "closed":
        if not program.next_expected_deadline:
            return "No confirmed next call."
        if estimated:
            return f"The next call is expected around {_fmt(program.next_expected_deadline)}, based on this year. {CHECK}"
        return f"Next deadline: {_fmt(program.next_expected_deadline)}."

    return "No deadline published yet."
def criterion_to_dict(criterion: EligibilityCriterion) -> dict[str, Any]:
    """One criterion row as the plain dict the engine reads (`id` = the CSV code)."""
    return {
        "id": criterion.code,
        "scope": criterion.scope,
        "field": criterion.field,
        "operator": criterion.operator,
        "value": criterion.value,
        "strength": criterion.strength,
        "to_verify": criterion.to_verify,
        "cycle": criterion.cycle,
    }


def criteria_for_program(program: Program) -> list[EligibilityCriterion]:
    """Scheme-level rules (same scheme and track) + this program's own rules, scheme first."""
    return list(
        EligibilityCriterion.objects
        .filter(scheme=program.scheme, track=program.track)
        .filter(Q(scope="scheme", program__isnull=True) | Q(program=program))
        .order_by("-scope", "code")
    )


def build_program_dict(program: Program) -> dict[str, Any]:
    """The `program` argument of evaluate_match(): program record + program["criteria"]."""
    return {
        "id": program.pk,
        "slug": program.slug,
        "name": program.name,
        "scheme_slug": program.scheme.slug,
        "track": program.track,
        "degree_level_offered": program.degree_level_offered,
        "field_of_study": program.field_of_study,
        "language_of_instruction": program.language_of_instruction,
        "country": program.country,
        "opening_date": program.opening_date,
        "deadline": program.deadline,
        "host_deadline": program.host_deadline,
        "deadline_rounds": list(program.deadline_rounds),
        "start_date": program.start_date,
        "criteria": [criterion_to_dict(c) for c in criteria_for_program(program)],
    }