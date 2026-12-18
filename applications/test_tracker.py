"""Sprint 3: tracker (#20), list sorted by deadline (#21), reminders (#22)."""
from datetime import date, timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from programs.models import FundingScheme, Program, RequiredDocument

from .models import Application
from .services import applications_by_deadline, applications_due_for_reminder, start_application

User = get_user_model()
TODAY = date.today()


def make_program(slug, deadline=None, rounds=None, host_deadline=None, scheme=None):
    scheme = scheme or FundingScheme.objects.get_or_create(
        slug="daad", defaults=dict(name="DAAD", operator="Op", type="scholarship", tracks=["master"],
                                   source_url="https://example.org", date_checked=TODAY))[0]
    return Program.objects.create(
        slug=slug, name=slug.upper(), country="DE", opportunity_type="scholarship", scheme=scheme,
        track="master", degree_level_offered="master", source_url="https://example.org", date_checked=TODAY,
        deadline=deadline, deadline_rounds=rounds or [], host_deadline=host_deadline,
    )


class NextDeadlineTests(TestCase):
    def test_rounds_give_the_next_round_ahead_then_the_last_one(self):
        p = make_program("p", rounds=["2027-01-10", "2027-05-01"])
        self.assertEqual(p.next_deadline(date(2026, 12, 1)), date(2027, 1, 10))
        self.assertEqual(p.next_deadline(date(2027, 2, 1)), date(2027, 5, 1))
        self.assertEqual(p.next_deadline(date(2027, 6, 1)), date(2027, 5, 1))

    def test_earliest_of_funding_and_host_deadline(self):
        p = make_program("p", deadline=date(2027, 1, 6), host_deadline=date(2026, 11, 26))
        self.assertEqual(p.next_deadline(), date(2026, 11, 26))

    def test_unknown(self):
        self.assertIsNone(make_program("p").next_deadline())


class TrackerViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="s@eligo.test", password="pw-12345678")
        self.other = User.objects.create_user(email="o@eligo.test", password="pw-12345678")
        self.program = make_program("prg-1", deadline=TODAY + timedelta(days=10))
        RequiredDocument.objects.create(scheme=self.program.scheme, program=self.program, name="CV")
        RequiredDocument.objects.create(scheme=self.program.scheme, program=self.program, name="Transcript")
        self.app, _ = start_application(self.user, self.program)
        self.item = self.app.items.get(name="CV")
        self.client.force_login(self.user)

    def toggle_url(self, item=None, app=None):
        return reverse("application_toggle_item", args=[(app or self.app).pk, (item or self.item).pk])

    def test_detail_shows_progress_countdown_and_status(self):
        r = self.client.get(reverse("application_detail", args=[self.app.pk]))
        self.assertContains(r, "0 of 2 documents ready")
        self.assertContains(r, "10 days left")
        self.assertContains(r, "Result received")

    def test_tick_and_untick(self):
        self.client.post(self.toggle_url(), {"done": "on"})
        self.item.refresh_from_db()
        self.assertTrue(self.item.is_done)
        self.assertIsNotNone(self.item.done_at)
        self.assertEqual(self.app.progress_percent, 50)

        self.client.post(self.toggle_url(), {})  # unticked checkbox sends nothing
        self.item.refresh_from_db()
        self.assertFalse(self.item.is_done)
        self.assertIsNone(self.item.done_at)

    def test_htmx_tick_returns_the_updated_progress_only(self):
        r = self.client.post(self.toggle_url(), {"done": "on"}, HTTP_HX_REQUEST="true")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'id="progress"')
        self.assertContains(r, "1 of 2 documents ready")
        self.assertNotContains(r, "<html")

    def test_get_is_not_allowed_on_toggle(self):
        self.assertEqual(self.client.get(self.toggle_url()).status_code, 405)

    def test_cannot_tick_another_students_item(self):
        self.client.force_login(self.other)
        r = self.client.post(self.toggle_url(), {"done": "on"})
        self.assertEqual(r.status_code, 404)
        self.item.refresh_from_db()
        self.assertFalse(self.item.is_done)

    def test_item_must_belong_to_the_application_in_the_url(self):
        other_program = make_program("prg-2")
        RequiredDocument.objects.create(scheme=other_program.scheme, program=other_program, name="Passport")
        other_app, _ = start_application(self.user, other_program)
        r = self.client.post(self.toggle_url(item=other_app.items.get()), {"done": "on"})
        self.assertEqual(r.status_code, 404)

    def test_change_status(self):
        r = self.client.post(reverse("application_status", args=[self.app.pk]), {"status": "submitted"}, follow=True)
        self.app.refresh_from_db()
        self.assertEqual(self.app.status, "submitted")
        self.assertContains(r, "Status changed to Submitted")

    def test_unknown_status_is_rejected(self):
        self.client.post(reverse("application_status", args=[self.app.pk]), {"status": "won"})
        self.app.refresh_from_db()
        self.assertEqual(self.app.status, "preparing")

    def test_cannot_change_another_students_status(self):
        self.client.force_login(self.other)
        r = self.client.post(reverse("application_status", args=[self.app.pk]), {"status": "submitted"})
        self.assertEqual(r.status_code, 404)

    def test_passed_deadline_shows_closed(self):
        self.program.deadline = TODAY - timedelta(days=1)
        self.program.save()
        r = self.client.get(reverse("application_detail", args=[self.app.pk]))
        self.assertContains(r, "Closed")
        self.assertContains(r, "deadline for this program has passed")

    def test_login_required(self):
        self.client.logout()
        r = self.client.get(reverse("application_detail", args=[self.app.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("login"), r.url)


class ListTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="s@eligo.test", password="pw-12345678")
        self.client.force_login(self.user)

    def start(self, program, user=None):
        return start_application(user or self.user, program)[0]

    def test_sorted_by_nearest_deadline_then_unknown_then_closed(self):
        late = self.start(make_program("late", deadline=TODAY + timedelta(days=40)))
        closed = self.start(make_program("closed", deadline=TODAY - timedelta(days=3)))
        unknown = self.start(make_program("unknown"))
        soon = self.start(make_program("soon", deadline=TODAY + timedelta(days=2)))
        self.assertEqual(applications_by_deadline(self.user), [soon, late, unknown, closed])

    def test_page_shows_only_own_applications_with_progress_and_days_left(self):
        mine = make_program("mine", deadline=TODAY + timedelta(days=5))
        RequiredDocument.objects.create(scheme=mine.scheme, program=mine, name="CV")
        self.start(mine)
        other = User.objects.create_user(email="o@eligo.test", password="pw-12345678")
        self.start(make_program("theirs"), user=other)

        r = self.client.get(reverse("application_list"))
        self.assertContains(r, "MINE")
        self.assertNotContains(r, "THEIRS")
        self.assertContains(r, "5 days left")
        self.assertContains(r, "0/1")
        self.assertContains(r, "Preparing")

    def test_empty_state(self):
        r = self.client.get(reverse("application_list"))
        self.assertContains(r, "You have not started any application yet")

    def test_program_page_offers_start_then_open(self):
        program = make_program("p1", deadline=TODAY + timedelta(days=5))
        url = reverse("program_detail", args=[program.slug])
        self.assertContains(self.client.get(url), "Start application")
        self.client.post(reverse("application_start", args=[program.pk]))
        self.assertContains(self.client.get(url), "Open my application")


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
