"""Email students whose application deadline is close: python manage.py send_deadline_reminders --days 7

Run it once a day (cron, Render/Railway scheduled job). Only applications in the "Preparing"
status are reminded, and each application gets at most one email per day.
"""
from django.core.management.base import BaseCommand

from applications.services import applications_due_for_reminder, send_deadline_reminder
from programs.services import next_deadline


class Command(BaseCommand):
    help = "Send a reminder email for applications whose deadline is within --days days."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=7, help="Remind when the deadline is this many days away or fewer (default 7).")
        parser.add_argument("--dry-run", action="store_true", help="List who would be reminded, send nothing.")

    def handle(self, *args, days, dry_run, **options):
        if days < 0:
            self.stderr.write("--days must be 0 or more.")
            return
        due = applications_due_for_reminder(days)
        for application in due:
            deadline = next_deadline(application.program)
            label = f"{application.user.email} - {application.program.name} (deadline {deadline:%d %b %Y})"
            if dry_run:
                self.stdout.write(f"would remind {label}")
                continue
            try:
                send_deadline_reminder(application)
            except Exception as exc:  # one failing address must not stop the others
                self.stderr.write(f"failed    {label}: {exc}")
            else:
                self.stdout.write(f"reminded  {label}")
        self.stdout.write(self.style.SUCCESS(f"{len(due)} application(s) due within {days} days."))
