"""Resolve the contract's program_id to the slugs used by the indexed sources."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProgramRef:
    slug: str
    scheme_slug: str


def resolve_program(program_id: int) -> ProgramRef | None:
    """None if the id does not exist. ASSUMES Program.slug and Program.scheme.slug (check below)."""
    from programs.models import Program  # imported here so ai/ can be imported without Django set up

    program = Program.objects.select_related("scheme").filter(pk=program_id).first()
    if program is None:
        return None
    return ProgramRef(slug=program.slug, scheme_slug=program.scheme.slug)