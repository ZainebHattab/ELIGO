from __future__ import annotations

from django.db import transaction

from programs.models import Program, RequiredDocument

from .models import Application, ChecklistItem


def start_application(user, program: Program) -> tuple[Application, bool]:
    """Create the user's application for a program and fill its checklist.

    Copies the scheme-level documents (program is NULL) and the program-level documents.
    Safe to call twice: the Application is reused and no checklist item is duplicated.
    A second call also adds documents the admin created since the first call,
    but never touches items the student already ticked.

    Returns (application, created), where `created` is True only for a new application.
    """
    with transaction.atomic():
        application, created = Application.objects.get_or_create(user=user, program=program)

        scheme_docs = RequiredDocument.objects.filter(scheme=program.scheme_id, program__isnull=True)
        program_docs = RequiredDocument.objects.filter(program=program)

        items = [
            ChecklistItem(application=application, name=doc.name, note=doc.note, origin=origin)
            for origin, docs in (
                (ChecklistItem.Origin.SCHEME, scheme_docs),
                (ChecklistItem.Origin.PROGRAM, program_docs),
            )
            for doc in docs  # RequiredDocument.Meta.ordering = order, name
        ]
        # ON CONFLICT DO NOTHING on (application, origin, name): rerun-safe, and it also
        # absorbs two documents with the same name inside one origin.
        ChecklistItem.objects.bulk_create(items, ignore_conflicts=True)

    return application, created