from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from programs.models import FundingScheme, Program, RequiredDocument

from .models import Application
from .services import dashboard_rows, start_application

TODAY = date(2026, 12, 18)


def make_user(email: str):
    return get_user_model().objects.create_user(email=email, password="pw-12345-x")


class TrackerViewTests(TestCase):
    def setUp(self) -> None:
        self.owner = make_user("owner@example.com")
        self.other = make_user("other@example.com")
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
        self.application, _ = start_application(self.owner, program)
        self.item = self.application.items.first()

    def test_anonymous_is_redirected_to_login(self) -> None:
        url = reverse("application_detail", args=[self.application.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    def test_owner_sees_the_page(self) -> None:
        self.client.force_login(self.owner)
        response = self.client.get(reverse("application_detail", args=[self.application.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "0 of 2")

    def test_other_user_gets_404_on_page(self) -> None:
        self.client.force_login(self.other)
        response = self.client.get(reverse("application_detail", args=[self.application.pk]))
        self.assertEqual(response.status_code, 404)

    def test_ticking_updates_progress(self) -> None:
        self.client.force_login(self.owner)
        url = reverse("application_item_toggle", args=[self.application.pk, self.item.pk])
        self.client.post(url, {"done": "1"})
        self.assertEqual(self.application.progress(), (1, 2))
        self.assertEqual(self.application.progress_percent, 50)

    def test_double_tick_stays_ticked(self) -> None:
        self.client.force_login(self.owner)
        url = reverse("application_item_toggle", args=[self.application.pk, self.item.pk])
        self.client.post(url, {"done": "1"})
        self.client.post(url, {"done": "1"})
        self.assertEqual(self.application.progress(), (1, 2))

    def test_other_user_cannot_tick_my_item(self) -> None:
        self.client.force_login(self.other)
        url = reverse("application_item_toggle", args=[self.application.pk, self.item.pk])
        response = self.client.post(url, {"done": "1"})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.application.progress(), (0, 2))

    def test_toggle_requires_post(self) -> None:
        self.client.force_login(self.owner)
        url = reverse("application_item_toggle", args=[self.application.pk, self.item.pk])
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_change_status(self) -> None:
        self.client.force_login(self.owner)
        self.client.post(reverse("application_status", args=[self.application.pk]), {"status": "submitted"})
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, "submitted")

    def test_unknown_status_is_ignored(self) -> None:
        self.client.force_login(self.owner)
        self.client.post(reverse("application_status", args=[self.application.pk]), {"status": "won"})
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.PREPARING)

class DashboardTests(TestCase):
    def setUp(self) -> None:
        self.user = make_user("dash@example.com")
        self.other = make_user("dash-other@example.com")
        self.scheme = FundingScheme.objects.create(
            slug="s", name="S", operator="Op", type="scholarship",
            source_url="https://example.org", date_checked=TODAY,
        )

    def _program(self, slug: str, deadline: date | None) -> Program:
        return Program.objects.create(
            slug=slug, name=slug.upper(), country="DE", opportunity_type="scholarship",
            scheme=self.scheme, track="master", degree_level_offered="master",
            deadline=deadline, source_url="https://example.org", date_checked=TODAY,
        )

    def test_sorted_nearest_first_and_closed_last(self) -> None:
        late = self._program("late", date(2027, 3, 1))
        soon = self._program("soon", date(2027, 1, 15))
        closed = self._program("closed", date(2026, 12, 1))
        nodate = self._program("nodate", None)
        for program in (late, closed, nodate, soon):
            start_application(self.user, program)
        slugs = [r.application.program.slug for r in dashboard_rows(self.user, TODAY)]
        self.assertEqual(slugs, ["soon", "late", "closed", "nodate"])

    def test_only_own_applications(self) -> None:
        start_application(self.user, self._program("mine", date(2027, 1, 15)))
        start_application(self.other, self._program("theirs", date(2027, 1, 15)))
        slugs = [r.application.program.slug for r in dashboard_rows(self.user, TODAY)]
        self.assertEqual(slugs, ["mine"])

    def test_anonymous_is_redirected(self) -> None:
        response = self.client.get(reverse("application_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    def test_page_shows_own_application(self) -> None:
        start_application(self.user, self._program("mine", date(2027, 1, 15)))
        self.client.force_login(self.user)
        response = self.client.get(reverse("application_list"))
        self.assertContains(response, "MINE")

    def test_empty_state(self) -> None:
        self.client.force_login(self.user)
        response = self.client.get(reverse("application_list"))
        self.assertContains(response, "not started any application")

class StartButtonTests(TestCase):
    def setUp(self) -> None:
        self.user = make_user("btn@example.com")
        scheme = FundingScheme.objects.create(
            slug="s", name="S", operator="Op", type="scholarship",
            source_url="https://example.org", date_checked=TODAY,
        )
        self.program = Program.objects.create(
            slug="p", name="P", country="DE", opportunity_type="scholarship", scheme=scheme,
            track="master", degree_level_offered="master",
            source_url="https://example.org", date_checked=TODAY,
        )

    def test_logged_in_sees_start_form(self) -> None:
        self.client.force_login(self.user)
        response = self.client.get(reverse("program_detail", args=[self.program.slug]))
        self.assertContains(response, reverse("application_start", args=[self.program.pk]))

    def test_anonymous_does_not_see_start_form(self) -> None:
        response = self.client.get(reverse("program_detail", args=[self.program.slug]))
        self.assertNotContains(response, reverse("application_start", args=[self.program.pk]))

    def test_click_creates_application_and_redirects_to_tracker(self) -> None:
        self.client.force_login(self.user)
        response = self.client.post(reverse("application_start", args=[self.program.pk]))
        application = Application.objects.get(user=self.user, program=self.program)
        self.assertRedirects(response, reverse("application_detail", args=[application.pk]))