"""Critical flows (#30): register, log in, log out, password reset. Account deletion (#11)."""
from datetime import date

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from applications.services import start_application
from assistant.models import ChatMessage
from generation.models import GeneratedDocument
from profiles.models import Profile
from programs.models import FundingScheme, Program

User = get_user_model()
PASSWORD = "Strong-pass-2026"


class AuthFlowTests(TestCase):
    def test_register_logs_in_and_opens_the_profile(self):
        r = self.client.post(reverse("register"), {"email": "new@eligo.test", "password1": PASSWORD, "password2": PASSWORD})
        self.assertRedirects(r, reverse("profile_edit"))
        self.assertTrue(User.objects.filter(email="new@eligo.test", role="student", is_staff=False).exists())
        self.assertEqual(int(self.client.session["_auth_user_id"]), User.objects.get().pk)

    def test_duplicate_email_is_refused(self):
        User.objects.create_user(email="a@eligo.test", password=PASSWORD)
        r = self.client.post(reverse("register"), {"email": "a@eligo.test", "password1": PASSWORD, "password2": PASSWORD})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(User.objects.count(), 1)

    def test_weak_password_is_refused(self):
        self.client.post(reverse("register"), {"email": "w@eligo.test", "password1": "123", "password2": "123"})
        self.assertFalse(User.objects.exists())

    def test_login_and_logout(self):
        User.objects.create_user(email="a@eligo.test", password=PASSWORD)
        r = self.client.post(reverse("login"), {"username": "a@eligo.test", "password": PASSWORD})
        self.assertRedirects(r, reverse("home"))
        self.assertIn("_auth_user_id", self.client.session)
        self.client.post(reverse("logout"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_wrong_password(self):
        User.objects.create_user(email="a@eligo.test", password=PASSWORD)
        r = self.client.post(reverse("login"), {"username": "a@eligo.test", "password": "nope"})
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_needs_post(self):
        user = User.objects.create_user(email="a@eligo.test", password=PASSWORD)
        self.client.force_login(user)
        self.client.get(reverse("logout"))
        self.assertIn("_auth_user_id", self.client.session)

    def test_password_reset_sends_a_link_without_revealing_accounts(self):
        User.objects.create_user(email="a@eligo.test", password=PASSWORD)
        for email in ("a@eligo.test", "nobody@eligo.test"):
            r = self.client.post(reverse("password_reset"), {"email": email})
            self.assertRedirects(r, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/accounts/reset/", mail.outbox[0].body)


class DeleteAccountTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="s@eligo.test", password=PASSWORD)
        self.other = User.objects.create_user(email="o@eligo.test", password=PASSWORD)
        Profile.objects.create(user=self.user)
        scheme = FundingScheme.objects.create(slug="daad", name="DAAD", operator="DAAD", type="scholarship",
                                              source_url="https://example.org", date_checked=date(2026, 11, 1))
        self.program = Program.objects.create(
            slug="prg-d01", name="ML", country="DE", opportunity_type="scholarship", scheme=scheme, track="master",
            degree_level_offered="master", source_url="https://example.org", date_checked=date(2026, 11, 1))
        for user in (self.user, self.other):
            start_application(user, self.program)
            ChatMessage.objects.create(user=user, question="q", answer="a", found=True)
            GeneratedDocument.objects.create(user=user, program=self.program, kind="letter", text="x")
        self.client.force_login(self.user)
        self.url = reverse("account_delete")

    def test_confirmation_page_lists_what_will_be_deleted(self):
        r = self.client.get(self.url)
        self.assertContains(r, "1 application")
        self.assertContains(r, "1 assistant message")
        self.assertContains(r, "cannot be undone")

    def test_wrong_password_or_missing_tick_deletes_nothing(self):
        self.client.post(self.url, {"password": "nope", "confirm": "on"})
        self.client.post(self.url, {"password": PASSWORD})
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

    def test_delete_removes_everything_and_logs_out(self):
        r = self.client.post(self.url, {"password": PASSWORD, "confirm": "on"}, follow=True)
        self.assertRedirects(r, reverse("home"))
        self.assertContains(r, "have been deleted")
        self.assertFalse(User.objects.filter(email="s@eligo.test").exists())
        self.assertFalse(Profile.objects.filter(user_id=self.user.pk).exists())
        self.assertEqual(ChatMessage.objects.filter(user_id=self.user.pk).count(), 0)
        self.assertEqual(GeneratedDocument.objects.filter(user_id=self.user.pk).count(), 0)
        self.assertEqual(self.program.applications.count(), 1)  # only the other student's
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(self.client.get(reverse("profile_edit")).status_code, 302)

    def test_other_students_are_untouched(self):
        self.client.post(self.url, {"password": PASSWORD, "confirm": "on"})
        self.assertEqual(self.other.applications.count(), 1)
        self.assertEqual(self.other.chat_messages.count(), 1)
        self.assertEqual(self.other.generated_documents.count(), 1)
