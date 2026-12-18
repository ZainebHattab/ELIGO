from __future__ import annotations

from datetime import date

from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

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

def set_item_done(item: ChecklistItem, done: bool) -> ChecklistItem:
    """Tick or untick one checklist item; done_at records when it was ticked."""
    item.is_done = done
    item.done_at = timezone.now() if done else None
    item.save(update_fields=["is_done", "done_at"])
    return item


def set_status(application: Application, status: str) -> Application:
    """Change the application status. Raises ValueError for an unknown status."""
    if status not in Application.Status.values:
        raise ValueError(f"Unknown status: {status!r}")
    application.status = status
    application.save(update_fields=["status", "updated_at"])
    return application


def _deadline_sort_key(application: Application, today: date) -> tuple:
    """Nearest deadline still ahead first, then unknown deadlines, then closed ones (most recent first)."""
    days = application.days_left(today)
    if days is None:
        return (1, 0)
    if days < 0:
        return (2, -days)
    return (0, days)


def applications_by_deadline(user, today: date | None = None) -> list[Application]:
    """The user's own applications, the most urgent first."""
    today = today or date.today()
    applications = (
        Application.objects.filter(user=user)
        .select_related("program", "program__scheme")
        .annotate(done_count=Count("items", filter=Q(items__is_done=True)), item_count=Count("items"))
    )
    return sorted(applications, key=lambda a: (_deadline_sort_key(a, today), a.program.name))


def applications_due_for_reminder(days: int, today: date | None = None) -> list[Application]:
    """Preparing applications whose deadline is between today and `days` days ahead,
    not yet reminded today. Submitted applications and results never get a reminder."""
    today = today or date.today()
    candidates = (
        Application.objects.filter(status=Application.Status.PREPARING, user__is_active=True)
        .exclude(reminder_sent_on=today)
        .select_related("user", "program")
    )
    due = []
    for application in candidates:
        left = application.days_left(today)
        if left is not None and 0 <= left <= days:
            due.append(application)
    return due


def send_deadline_reminder(application: Application, today: date | None = None) -> None:
    """Email one reminder and record the day it was sent."""
    today = today or date.today()
    left = application.days_left(today)
    done, total = application.progress()
    when = "today" if left == 0 else ("tomorrow" if left == 1 else f"in {left} days")
    deadline = application.program.next_deadline(today)
    body = (
        f"Hello,\n\n"
        f"The deadline for {application.program.name} is {when} ({deadline:%d %B %Y}).\n"
        f"Your checklist: {done} of {total} documents ready.\n\n"
        f"Check the official page before submitting: {application.program.source_url}\n\n"
        f"ELIGO"
    )
    send_mail(
        subject=f"ELIGO reminder: {application.program.name} deadline {when}",
        message=body,
        from_email=None,
        recipient_list=[application.user.email],
    )
    application.reminder_sent_on = today
    application.save(update_fields=["reminder_sent_on"])
