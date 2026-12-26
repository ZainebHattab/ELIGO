from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from django.db import transaction
from django.utils import timezone

from programs.models import Program, RequiredDocument
from programs.services import cycle_message, next_deadline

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

@dataclass(frozen=True)
class DeadlineInfo:
    """What the tracker shows next to the deadline."""
    deadline: date | None   # None = nothing to count down to
    days_left: int | None   # None whenever deadline is None
    message: str            # the one-line cycle message


def deadline_info(program: Program, today: date | None = None) -> DeadlineInfo:
    """Countdown only for an open cycle; otherwise the cycle message alone."""
    today = today or date.today()
    deadline = next_deadline(program, today)
    days_left = (deadline - today).days if deadline else None
    return DeadlineInfo(deadline, days_left, cycle_message(program, today))


def set_item_done(item: ChecklistItem, done: bool) -> ChecklistItem:
    """Tick or untick one checklist item and record when."""
    item.is_done = done
    item.done_at = timezone.now() if done else None
    item.save(update_fields=["is_done", "done_at"])
    return item


def set_status(application: Application, status: str) -> Application:
    """Change the application status. Any of the 3 values is allowed (a student may go back)."""
    if status not in Application.Status.values:
        raise ValueError(f"Unknown status: {status!r}")
    application.status = status
    application.save(update_fields=["status", "updated_at"])  # updated_at is auto_now: it must be listed
    return application

@dataclass(frozen=True)
class DashboardRow:
    application: Application
    info: DeadlineInfo
    percent: int


def dashboard_rows(user, today: date | None = None) -> list[DashboardRow]:
    """The user's applications, nearest deadline first; no countdown (closed/unknown) last."""
    today = today or date.today()
    applications = Application.objects.filter(user=user).select_related("program")
    rows = [
        DashboardRow(app, deadline_info(app.program, today), app.progress_percent)
        for app in applications
    ]
    rows.sort(key=lambda r: (r.info.deadline is None, r.info.deadline or date.max, r.application.program.name))
    return rows

# --- Deadline reminders (issue #22) -------------------------------------------------------------

def applications_due_for_reminder(days: int, today: date | None = None) -> list[Application]:
    """Preparing applications whose deadline is between today and `days` days ahead,
    not reminded yet today. Submitted applications and results never get a reminder;
    a closed cycle has no next_deadline, so it never does either."""
    today = today or date.today()
    candidates = (
        Application.objects.filter(status=Application.Status.PREPARING, user__is_active=True)
        .exclude(reminder_sent_on=today)
        .select_related("user", "program")
    )
    due = []
    for application in candidates:
        deadline = next_deadline(application.program, today)
        if deadline is not None and 0 <= (deadline - today).days <= days:
            due.append(application)
    return due


def send_deadline_reminder(application: Application, today: date | None = None) -> None:
    """Email one reminder and record the day it was sent."""
    from django.core.mail import send_mail

    today = today or date.today()
    deadline = next_deadline(application.program, today)
    left = (deadline - today).days
    done, total = application.progress()
    when = "today" if left == 0 else ("tomorrow" if left == 1 else f"in {left} days")
    send_mail(
        subject=f"ELIGO reminder: {application.program.name} deadline {when}",
        message=(
            f"Hello,\n\nThe deadline for {application.program.name} is {when} ({deadline:%d %B %Y}).\n"
            f"Your checklist: {done} of {total} documents ready.\n\n"
            f"Check the official page before submitting: {application.program.source_url}\n\nELIGO"
        ),
        from_email=None,
        recipient_list=[application.user.email],
    )
    application.reminder_sent_on = today
    application.save(update_fields=["reminder_sent_on"])
