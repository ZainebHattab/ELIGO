"""#22: deadline reminders (send_deadline_reminders command)."""
from datetime import date, timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase

from programs.models import FundingScheme, Program

from .models import Application
from .services import applications_due_for_reminder, start_application

User = get_user_model()
TODAY = date.today()


def make_program(slug, deadline):
    scheme, _ = FundingScheme.objects.get_or_create(
        slug="daad", defaults=dict(name="DAAD", operator="Op", type="scholarship", tracks=["master"],
                                   source_url="https://example.org", date_checked=TODAY))
    return Program.objects.create(
        slug=slug, name=slug.upper(), country="DE", opportunity_type="scholarship", scheme=scheme,
        track="master", degree_level_offered="master", source_url="https://example.org", date_checked=TODAY,
        deadline=deadline,
    )


class ReminderTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="s@eligo.test", password="pw-12345678")

    def app(self, slug, days, status=Application.Status.PREPARING):
        application, _ = start_application(self.user, make_program(slug, deadline=TODAY + timedelta(days=days)))
        application.status = status
        application.save()
        return application

    def test_only_preparing_applications_within_the_window(self):
        due = self.app("due", 3)
        self.app("today", 0)
        self.app("far", 30)
        self.app("passed", -1)
        self.app("submitted", 3, Application.Status.SUBMITTED)
        self.app("result", 3, Application.Status.RESULT_RECEIVED)
        slugs = sorted(a.program.slug for a in applications_due_for_reminder(7))
        self.assertEqual(slugs, ["due", "today"])
        self.assertIn(due, applications_due_for_reminder(3))
        self.assertNotIn(due, applications_due_for_reminder(2))

    def test_command_sends_one_email_per_application_per_day(self):
        self.app("due", 3)
        self.app("submitted", 3, Application.Status.SUBMITTED)
        out = StringIO()
        call_command("send_deadline_reminders", "--days", "7", stdout=out)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["s@eligo.test"])
        self.assertIn("in 3 days", mail.outbox[0].subject)
        self.assertIn("1 application(s)", out.getvalue())

        call_command("send_deadline_reminders", "--days", "7", stdout=StringIO())
        self.assertEqual(len(mail.outbox), 1)  # already reminded today

    def test_dry_run_sends_nothing(self):
        self.app("due", 1)
        out = StringIO()
        call_command("send_deadline_reminders", "--dry-run", stdout=out)
        self.assertEqual(mail.outbox, [])
        self.assertIn("would remind", out.getvalue())
