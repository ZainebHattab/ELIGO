"""#32: the demo account is created, complete, and can be rebuilt."""
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from matching.services import compute_matches
from profiles.services import missing_required_fields



class SeedDemoTests(TestCase):
    def test_needs_programs(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo", stdout=StringIO())

    def test_demo_account_is_ready_for_the_whole_flow(self):
        call_command("load_programs", stdout=StringIO())
        call_command("seed_demo", stdout=StringIO())
        call_command("seed_demo", stdout=StringIO())  # running twice rebuilds, never duplicates
        user = get_user_model().objects.get(email="demo@eligo.tn")
        self.assertTrue(user.check_password("Eligo-demo-2026"))
        self.assertFalse(user.is_staff)
        self.assertEqual(missing_required_fields(user.profile), [])
        self.assertTrue(user.profile.consent_ai_processing)
        statuses = {m.result["status"] for m in compute_matches(user.profile)}
        self.assertTrue({"eligible", "not_eligible"} <= statuses)  # the demo shows both sides
        self.assertEqual(user.applications.count(), 3)
        self.assertEqual(user.generated_documents.filter(kind="letter").count(), 1)
        self.client.force_login(user)
        for url in ("/matches/", "/applications/", "/documents/", "/assistant/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)
