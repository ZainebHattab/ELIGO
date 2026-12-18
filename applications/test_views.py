from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from programs.models import FundingScheme, Program, RequiredDocument

from .models import Application
from .services import start_application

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