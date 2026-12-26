"""#26 letter, #27 CV + PDF, #9 consent blocks generation, ownership."""
from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from profiles.models import Education, LanguageSkill, Profile
from programs.models import FundingScheme, Program

from .models import GeneratedDocument
from .services import sections_from_post

User = get_user_model()


def make_program(slug="prg-d01"):
    scheme, _ = FundingScheme.objects.get_or_create(
        slug="daad", defaults=dict(name="DAAD study scholarships", operator="DAAD", type="scholarship",
                                   tracks=["master"], source_url="https://example.org", date_checked=date(2026, 11, 1)))
    return Program.objects.create(
        slug=slug, name="Machine Learning (M.Sc.)", institution="University of Tübingen", country="DE",
        opportunity_type="scholarship", scheme=scheme, track="master", degree_level_offered="master",
        language_of_instruction="en", source_url="https://example.org", date_checked=date(2026, 11, 1),
    )


@override_settings()
class GenerationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="s@eligo.test", password="pw-12345678", first_name="Amira", last_name="Ben Salah")
        self.profile = Profile.objects.create(
            user=self.user, current_level="bachelor", field_of_study="computer_science", gpa_value=15.5, gpa_scale="20",
            interests=["NLP"], consent_ai_processing=True,
        )
        Education.objects.create(profile=self.profile, degree="Licence in Computer Science", institution="TEK-UP", year=2026)
        LanguageSkill.objects.create(profile=self.profile, language="en", cefr_level="C1", certificate_type="ielts", certificate_score=7)
        self.program = make_program()
        self.client.force_login(self.user)

    def generate(self, kind):
        return self.client.post(reverse("document_create"), {"program": self.program.pk, "kind": kind}, follow=True)

    def test_letter_is_generated_saved_and_editable(self):
        r = self.generate("letter")
        doc = GeneratedDocument.objects.get()
        self.assertRedirects(r, reverse("document_edit", args=[doc.pk]))
        self.assertEqual(doc.kind, "letter")
        self.assertIn("Machine Learning (M.Sc.)", doc.text)
        self.assertIn("15.5/20", doc.text)
        self.assertEqual(doc.heading, "Amira Ben Salah")
        self.assertTrue(doc.text.rstrip().endswith("Yours sincerely,\nAmira Ben Salah"))
        self.assertContains(r, "square brackets")

        self.client.post(reverse("document_edit", args=[doc.pk]), {"heading": "Amira B.", "text": "My own letter."})
        doc.refresh_from_db()
        self.assertEqual((doc.text, doc.heading), ("My own letter.", "Amira B."))

    def test_cv_uses_human_labels_and_can_be_edited(self):
        self.generate("cv")
        doc = GeneratedDocument.objects.get()
        sections = {s["title"]: s["lines"] for s in doc.sections}
        self.assertIn("English: C1 (IELTS 7", sections["Languages"][0])
        self.assertIn("Bachelor student in computer science", sections["Profile"][0])

        self.client.post(reverse("document_edit", args=[doc.pk]), {
            "heading": "Amira", "section_title": ["Education", "Projects", ""],
            "section_lines": ["2026 - Licence, TEK-UP\n", "ELIGO platform\nChatbot", ""],
        })
        doc.refresh_from_db()
        self.assertEqual(doc.sections, [
            {"title": "Education", "lines": ["2026 - Licence, TEK-UP"]},
            {"title": "Projects", "lines": ["ELIGO platform", "Chatbot"]},
        ])

    def test_pdf_export(self):
        for kind in ("cv", "letter"):
            self.generate(kind)
        for doc in GeneratedDocument.objects.all():
            r = self.client.get(reverse("document_pdf", args=[doc.pk]))
            self.assertEqual(r["Content-Type"], "application/pdf")
            self.assertTrue(r.content.startswith(b"%PDF"))
            self.assertIn("attachment", r["Content-Disposition"])

    def test_generation_is_blocked_without_consent(self):
        self.profile.consent_ai_processing = False
        self.profile.save()
        with patch("generation.services.generate_letter") as gen:
            r = self.generate("letter")
        gen.assert_not_called()
        self.assertFalse(GeneratedDocument.objects.exists())
        self.assertContains(r, "you have not agreed to AI processing")
        self.assertContains(self.client.get(reverse("document_list")), "Generation is off")

    def test_no_profile_counts_as_no_consent(self):
        self.profile.delete()
        self.generate("cv")
        self.assertFalse(GeneratedDocument.objects.exists())

    @patch("generation.services.generate_letter", side_effect=TimeoutError("slow"))
    def test_ai_failure_shows_a_friendly_message(self, _):
        r = self.generate("letter")
        self.assertContains(r, "temporarily unavailable")
        self.assertNotContains(r, "TimeoutError")

    def test_documents_are_private(self):
        self.generate("letter")
        doc = GeneratedDocument.objects.get()
        other = User.objects.create_user(email="o@eligo.test", password="pw-12345678")
        self.client.force_login(other)
        for name in ("document_edit", "document_pdf"):
            self.assertEqual(self.client.get(reverse(name, args=[doc.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("document_delete", args=[doc.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("document_list")), "Machine Learning (M.Sc.) </a>")
        self.assertEqual(other.generated_documents.count(), 0)

    def test_login_required(self):
        self.client.logout()
        r = self.client.get(reverse("document_list"))
        self.assertIn(reverse("login"), r.url)

    def test_g6_editable_output_for_every_program(self):
        programs = [self.program] + [make_program(f"prg-x{i}") for i in range(4)]
        for program in programs:
            for kind in ("letter", "cv"):
                self.client.post(reverse("document_create"), {"program": program.pk, "kind": kind})
        self.assertEqual(GeneratedDocument.objects.count(), 10)
        for doc in GeneratedDocument.objects.all():
            self.assertEqual(self.client.get(reverse("document_edit", args=[doc.pk])).status_code, 200)

    def test_delete(self):
        self.generate("cv")
        doc = GeneratedDocument.objects.get()
        self.client.post(reverse("document_delete", args=[doc.pk]))
        self.assertFalse(GeneratedDocument.objects.exists())


class SectionsFromPostTests(TestCase):
    def test_blank_lines_and_empty_sections_dropped(self):
        self.assertEqual(sections_from_post(["A", "", " "], ["x\n\n y ", "", ""]), [{"title": "A", "lines": ["x", "y"]}])

    def test_lines_without_title_get_a_default_title(self):
        self.assertEqual(sections_from_post([""], ["x"]), [{"title": "Section", "lines": ["x"]}])
