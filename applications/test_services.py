from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from programs.models import FundingScheme, Program, RequiredDocument

from .models import Application, ChecklistItem
from .services import start_application

User = get_user_model()
CHECKED = date(2026, 11, 1)


def make_scheme(slug="daad"):
    return FundingScheme.objects.create(
        slug=slug, name=slug.upper(), operator="Op", type="scholarship", tracks=["master"],
        source_url="https://example.org", date_checked=CHECKED,
    )


def make_program(scheme, slug="prg-1"):
    return Program.objects.create(
        slug=slug, name=slug, country="DE", opportunity_type="scholarship", scheme=scheme,
        track="master", degree_level_offered="master", source_url="https://example.org", date_checked=CHECKED,
    )


def names(application, origin=None):
    items = application.items.all()
    if origin:
        items = items.filter(origin=origin)
    return sorted(items.values_list("name", flat=True))


class StartApplicationServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="pw-12345-x")
        self.scheme = make_scheme()
        self.program = make_program(self.scheme)

    def test_scheme_and_program_documents_are_copied_with_their_origin(self):
        RequiredDocument.objects.create(scheme=self.scheme, name="Passport")
        RequiredDocument.objects.create(scheme=self.scheme, program=self.program, name="Motivation letter", note="1 page")
        application, created = start_application(self.user, self.program)
        self.assertTrue(created)
        self.assertEqual(names(application, "scheme"), ["Passport"])
        self.assertEqual(names(application, "program"), ["Motivation letter"])
        self.assertEqual(application.items.get(name="Motivation letter").note, "1 page")

    def test_documents_of_another_program_of_the_same_scheme_are_not_copied(self):
        other = make_program(self.scheme, slug="prg-2")
        RequiredDocument.objects.create(scheme=self.scheme, program=other, name="Other program only")
        application, _ = start_application(self.user, self.program)
        self.assertEqual(application.items.count(), 0)

    def test_documents_of_another_scheme_are_not_copied(self):
        RequiredDocument.objects.create(scheme=make_scheme("eiffel"), name="Eiffel form")
        application, _ = start_application(self.user, self.program)
        self.assertEqual(application.items.count(), 0)

    def test_program_without_documents_gives_an_empty_checklist(self):
        application, created = start_application(self.user, self.program)
        self.assertTrue(created)
        self.assertEqual(application.items.count(), 0)
        self.assertEqual(application.progress_percent, 0)

    def test_calling_twice_creates_no_duplicate(self):
        RequiredDocument.objects.create(scheme=self.scheme, name="Passport")
        RequiredDocument.objects.create(scheme=self.scheme, program=self.program, name="CV")
        first, created_first = start_application(self.user, self.program)
        second, created_second = start_application(self.user, self.program)
        self.assertTrue(created_first)
        self.assertFalse(created_second)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Application.objects.count(), 1)
        self.assertEqual(ChecklistItem.objects.count(), 2)

    def test_second_call_keeps_ticked_items(self):
        RequiredDocument.objects.create(scheme=self.scheme, name="Passport")
        application, _ = start_application(self.user, self.program)
        ChecklistItem.objects.filter(application=application).update(is_done=True)
        start_application(self.user, self.program)
        self.assertTrue(application.items.get(name="Passport").is_done)

    def test_second_call_adds_a_document_created_in_between(self):
        RequiredDocument.objects.create(scheme=self.scheme, name="Passport")
        application, _ = start_application(self.user, self.program)
        RequiredDocument.objects.create(scheme=self.scheme, program=self.program, name="Transcript")
        start_application(self.user, self.program)
        self.assertEqual(names(application), ["Passport", "Transcript"])

    def test_same_name_in_scheme_and_program_keeps_both(self):
        RequiredDocument.objects.create(scheme=self.scheme, name="CV")
        RequiredDocument.objects.create(scheme=self.scheme, program=self.program, name="CV")
        application, _ = start_application(self.user, self.program)
        self.assertEqual(application.items.count(), 2)

    def test_two_users_get_separate_applications_and_checklists(self):
        RequiredDocument.objects.create(scheme=self.scheme, name="Passport")
        other = User.objects.create_user(email="b@example.com", password="pw-12345-x")
        mine, _ = start_application(self.user, self.program)
        theirs, created = start_application(other, self.program)
        self.assertTrue(created)
        self.assertNotEqual(mine.pk, theirs.pk)
        ChecklistItem.objects.filter(application=mine).update(is_done=True)
        self.assertFalse(theirs.items.get(name="Passport").is_done)


class StartApplicationViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="pw-12345-x")
        self.scheme = make_scheme()
        self.program = make_program(self.scheme)
        RequiredDocument.objects.create(scheme=self.scheme, name="Passport")
        self.url = reverse("application_start", args=[self.program.pk])

    def test_anonymous_user_is_sent_to_login_and_nothing_is_created(self):
        response = self.client.post(self.url)
        self.assertRedirects(response, f"{reverse('login')}?next={self.url}")
        self.assertEqual(Application.objects.count(), 0)

    def test_get_is_not_allowed(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(Application.objects.count(), 0)

    def test_post_creates_the_application_and_redirects_to_it(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url)
        application = Application.objects.get(user=self.user, program=self.program)
        self.assertRedirects(response, reverse("application_detail", args=[application.pk]))
        self.assertEqual(application.items.count(), 1)

    def test_post_twice_reuses_the_application(self):
        self.client.force_login(self.user)
        self.client.post(self.url)
        self.client.post(self.url)
        self.assertEqual(Application.objects.count(), 1)
        self.assertEqual(ChecklistItem.objects.count(), 1)

    def test_unknown_program_is_404(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(reverse("application_start", args=[9999])).status_code, 404)

    def test_detail_shows_the_checklist_to_its_owner(self):
        self.client.force_login(self.user)
        self.client.post(self.url)
        application = Application.objects.get()
        response = self.client.get(reverse("application_detail", args=[application.pk]))
        self.assertContains(response, "Passport")

    def test_detail_of_another_student_is_404(self):
        application, _ = start_application(self.user, self.program)
        other = User.objects.create_user(email="b@example.com", password="pw-12345-x")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("application_detail", args=[application.pk])).status_code, 404)