from datetime import date

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase

from programs.models import FundingScheme, Program

from .models import Application
from .services import deadline_info, set_item_done, set_status, start_application
from programs.models import RequiredDocument

TODAY = date(2026, 12, 18)


class DeadlineInfoTests(SimpleTestCase):
    def test_open_cycle_has_countdown(self) -> None:
        info = deadline_info(Program(deadline=date(2027, 1, 15)), TODAY)
        self.assertEqual(info.deadline, date(2027, 1, 15))
        self.assertEqual(info.days_left, 28)

    def test_deadline_today_is_zero_days(self) -> None:
        info = deadline_info(Program(deadline=TODAY), TODAY)
        self.assertEqual(info.days_left, 0)

    def test_closed_cycle_has_no_countdown(self) -> None:
        info = deadline_info(Program(deadline=date(2026, 12, 1)), TODAY)
        self.assertIsNone(info.deadline)
        self.assertIsNone(info.days_left)
        self.assertEqual(info.message, "No confirmed next call.")

    def test_unknown_cycle_has_no_countdown(self) -> None:
        info = deadline_info(Program(), TODAY)
        self.assertIsNone(info.days_left)
        self.assertEqual(info.message, "No deadline published yet.")


class TrackerServiceTests(TestCase):
    def setUp(self) -> None:
        user = get_user_model().objects.create_user(email="t@example.com", password="pw-12345-x")
        scheme = FundingScheme.objects.create(
            slug="s", name="S", operator="Op", type="scholarship",
            source_url="https://example.org", date_checked=TODAY,
        )
        program = Program.objects.create(
            slug="p", name="P", country="DE", opportunity_type="scholarship", scheme=scheme,
            track="master", degree_level_offered="master",
            source_url="https://example.org", date_checked=TODAY,
        )
        RequiredDocument.objects.create(scheme=scheme, program=program, name="CV")
        RequiredDocument.objects.create(scheme=scheme, program=program, name="Transcript")
        self.application, _ = start_application(user, program)

    def test_ticking_updates_progress(self) -> None:
        self.assertEqual(self.application.progress(), (0, 2))
        set_item_done(self.application.items.first(), True)
        self.assertEqual(self.application.progress(), (1, 2))
        self.assertEqual(self.application.progress_percent, 50)

    def test_tick_records_time_and_untick_clears_it(self) -> None:
        item = set_item_done(self.application.items.first(), True)
        self.assertIsNotNone(item.done_at)
        item = set_item_done(item, False)
        self.assertIsNone(item.done_at)
        self.assertEqual(self.application.progress_percent, 0)

    def test_set_status(self) -> None:
        set_status(self.application, Application.Status.SUBMITTED)
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, "submitted")

    def test_set_status_rejects_unknown_value(self) -> None:
        with self.assertRaises(ValueError):
            set_status(self.application, "won")
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, "preparing")