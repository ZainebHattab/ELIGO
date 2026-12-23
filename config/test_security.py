"""#28 privacy and security, #29 error pages, #30 permissions on every personal page."""
import os
import subprocess
import sys
from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import path, reverse

from applications.services import start_application
from generation.models import GeneratedDocument
from programs.models import FundingScheme, Program, RequiredDocument

User = get_user_model()


def boom(request):
    raise RuntimeError("secret internal detail")


urlpatterns_with_error = [path("boom/", boom)]


class PermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email="owner@eligo.test", password="pw-12345678")
        cls.intruder = User.objects.create_user(email="intruder@eligo.test", password="pw-12345678")
        scheme = FundingScheme.objects.create(slug="daad", name="DAAD", operator="DAAD", type="scholarship",
                                              source_url="https://example.org", date_checked=date(2026, 11, 1))
        cls.program = Program.objects.create(
            slug="prg-d01", name="ML", country="DE", opportunity_type="scholarship", scheme=scheme, track="master",
            degree_level_offered="master", source_url="https://example.org", date_checked=date(2026, 11, 1))
        RequiredDocument.objects.create(scheme=scheme, program=cls.program, name="CV")
        cls.app, _ = start_application(cls.owner, cls.program)
        cls.item = cls.app.items.get()
        cls.doc = GeneratedDocument.objects.create(user=cls.owner, program=cls.program, kind="cv", sections=[])

    PRIVATE_GET = ["profile_edit", "matches", "application_list", "chat", "document_list", "account_delete"]

    def owned_urls(self):
        return {
            "GET": [reverse("application_detail", args=[self.app.pk]), reverse("document_edit", args=[self.doc.pk]),
                    reverse("document_pdf", args=[self.doc.pk])],
            "POST": [reverse("application_item_toggle", args=[self.app.pk, self.item.pk]),
                     reverse("application_status", args=[self.app.pk]), reverse("document_delete", args=[self.doc.pk])],
        }

    def test_every_personal_page_needs_login(self):
        urls = [reverse(n) for n in self.PRIVATE_GET] + self.owned_urls()["GET"]
        for url in urls:
            with self.subTest(url=url):
                r = self.client.get(url)
                self.assertEqual(r.status_code, 302)
                self.assertTrue(r.url.startswith(reverse("login")))
        for url in self.owned_urls()["POST"] + [reverse("application_start", args=[self.program.pk]), reverse("document_create")]:
            with self.subTest(url=url):
                self.assertEqual(self.client.post(url).status_code, 302)

    def test_another_students_items_are_404(self):
        self.client.force_login(self.intruder)
        for method, urls in self.owned_urls().items():
            for url in urls:
                with self.subTest(url=url):
                    r = self.client.get(url) if method == "GET" else self.client.post(url, {"status": "submitted", "done": "1"})
                    self.assertEqual(r.status_code, 404)
        self.app.refresh_from_db()
        self.assertEqual(self.app.status, "preparing")
        self.assertTrue(GeneratedDocument.objects.filter(pk=self.doc.pk).exists())

    def test_lists_show_only_own_data(self):
        self.client.force_login(self.intruder)
        self.assertNotContains(self.client.get(reverse("application_list")), reverse("application_detail", args=[self.app.pk]))
        self.assertNotContains(self.client.get(reverse("document_list")), reverse("document_edit", args=[self.doc.pk]))

    def test_students_cannot_reach_admin(self):
        self.client.force_login(self.owner)
        for url in ("/admin/", "/admin/accounts/user/", "/admin/assistant/knowledgesource/add/", "/admin/profiles/profile/"):
            with self.subTest(url=url):
                r = self.client.get(url)
                self.assertEqual(r.status_code, 302)
                self.assertIn("/admin/login/", r.url)

    def test_catalogue_stays_public(self):
        self.assertEqual(self.client.get(reverse("program_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("program_detail", args=[self.program.slug])).status_code, 200)


class ErrorPageTests(TestCase):
    def test_404_uses_the_site_layout(self):
        r = self.client.get("/does-not-exist/")
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, "This page does not exist", status_code=404)
        self.assertContains(r, 'class="navbar', status_code=404)

    @override_settings(ROOT_URLCONF=__name__)
    def test_500_is_friendly_and_hides_the_error(self):
        self.client.raise_request_exception = False
        r = self.client.get("/boom/")
        self.assertEqual(r.status_code, 500)
        self.assertContains(r, "Something went wrong on our side", status_code=500)
        self.assertNotContains(r, "secret internal detail", status_code=500)
        self.assertNotContains(r, "Traceback", status_code=500)


urlpatterns = urlpatterns_with_error


class ProductionSettingsTests(TestCase):
    """Load the settings in a fresh process, as production would, and read the security values."""

    def load(self, **env):
        code = ("import django, os; os.environ['DJANGO_SETTINGS_MODULE']='config.settings'; django.setup();"
                "from django.conf import settings as s;"
                "print(s.DEBUG, s.SESSION_COOKIE_SECURE, s.CSRF_COOKIE_SECURE, s.SECURE_SSL_REDIRECT, 'eligo.onrender.com' in s.ALLOWED_HOSTS)")
        base = {k: v for k, v in os.environ.items() if k not in ("DJANGO_DEBUG",)}
        base.update({"DJANGO_SECRET_KEY": "x" * 50, "RENDER_EXTERNAL_HOSTNAME": "eligo.onrender.com"}, **env)
        return subprocess.run([sys.executable, "-c", code], env=base, capture_output=True, text=True,
                              cwd=os.path.dirname(os.path.dirname(__file__)))

    def test_debug_is_off_and_cookies_are_secure_when_not_set(self):
        out = self.load(DJANGO_DEBUG="False")
        self.assertEqual(out.stdout.split(), ["False", "True", "True", "True", "True"], out.stderr)

    def test_insecure_default_key_is_refused_in_production(self):
        out = self.load(DJANGO_DEBUG="False", DJANGO_SECRET_KEY="django-insecure-abc")
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", out.stderr)
