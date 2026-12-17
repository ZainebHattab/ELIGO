from datetime import date

from django.db import IntegrityError, transaction
from django.test import TestCase

from accounts.models import User
from programs.models import FundingScheme, Program

from .models import Application, ChecklistItem


class ApplicationModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(email="student@demo.eligo", password="x")
        scheme = FundingScheme.objects.create(
            slug="daad-test", name="DAAD", operator="DAAD", type="scholarship",
            date_checked=date(2026, 11, 1),
        )
        cls.program = Program.objects.create(
            slug="prg-test", name="Test program", operator="op", institution="uni",
            country="DE", opportunity_type="scholarship", scheme=scheme,
            date_checked=date(2026, 11, 1),
        )


    def test_default_status_is_preparing(self):
        application = Application.objects.create(user=self.user, program=self.program)
        self.assertEqual(application.status, "preparing")

    def test_one_application_per_user_and_program(self):
        Application.objects.create(user=self.user, program=self.program)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Application.objects.create(user=self.user, program=self.program)

    def test_progress(self):
        application = Application.objects.create(user=self.user, program=self.program)
        for i in range(4):
            ChecklistItem.objects.create(application=application, name=f"doc {i}", origin="program", is_done=(i == 0))
        self.assertEqual(application.progress(), (1, 4))
        self.assertEqual(application.progress_percent, 25)

    def test_empty_checklist_is_zero_percent(self):
        application = Application.objects.create(user=self.user, program=self.program)
        self.assertEqual(application.progress_percent, 0)

    def test_item_cannot_be_duplicated_within_the_same_origin(self):
        application = Application.objects.create(user=self.user, program=self.program)
        ChecklistItem.objects.create(application=application, name="CV", origin="program")
        ChecklistItem.objects.create(application=application, name="CV", origin="scheme")  # other origin: allowed
        with self.assertRaises(IntegrityError), transaction.atomic():
            ChecklistItem.objects.create(application=application, name="CV", origin="program")