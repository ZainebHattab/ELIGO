"""#25 / G5: admin upload with validation, indexing button, deletion."""
import os
import shutil
import tempfile
from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from programs.models import FundingScheme, Program

from .forms import KnowledgeSourceForm
from .models import KnowledgeSource
from .services import MAX_UPLOAD_BYTES, index_knowledge_source

User = get_user_model()
TEXT = ("The application deadline is 15 January 2027. Applicants must hold a bachelor degree. " * 30).encode()
MEDIA = tempfile.mkdtemp(prefix="eligo-test-media-")


def make_program():
    scheme = FundingScheme.objects.create(
        slug="daad", name="DAAD", operator="Op", type="scholarship", tracks=["master"],
        source_url="https://example.org", date_checked=date(2026, 11, 1),
    )
    program = Program.objects.create(
        slug="prg-d01", name="D01", country="DE", opportunity_type="scholarship", scheme=scheme,
        track="master", degree_level_offered="master", source_url="https://example.org", date_checked=date(2026, 11, 1),
    )
    return scheme, program


def upload(name, content):
    return SimpleUploadedFile(name, content)


@override_settings(MEDIA_ROOT=MEDIA)
class UploadValidationTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def form(self, name, content, **data):
        return KnowledgeSourceForm(data={"title": "Guide", **data}, files={"file": upload(name, content)})

    def test_text_and_pdf_are_accepted(self):
        self.assertTrue(self.form("guide.txt", TEXT).is_valid())
        self.assertTrue(self.form("guide.pdf", b"%PDF-1.7\n...").is_valid())

    def test_other_types_are_refused(self):
        form = self.form("guide.docx", b"PK\x03\x04")
        self.assertFalse(form.is_valid())
        self.assertIn("Only .pdf, .txt, .md", form.errors["file"][0])

    def test_fake_pdf_is_refused(self):
        form = self.form("virus.pdf", b"MZ\x90\x00 not a pdf")
        self.assertFalse(form.is_valid())
        self.assertIn("not a real PDF", form.errors["file"][0])

    def test_binary_renamed_txt_is_refused(self):
        self.assertFalse(self.form("x.txt", b"\x00\x01\x02binary").is_valid())

    def test_too_large_is_refused(self):
        form = self.form("big.txt", b"a" * (MAX_UPLOAD_BYTES + 1))
        self.assertFalse(form.is_valid())
        self.assertIn("larger than 10 MB", form.errors["file"][0])

    def test_program_must_belong_to_the_chosen_scheme(self):
        _, program = make_program()
        other = FundingScheme.objects.create(slug="eiffel", name="Eiffel", operator="CF", type="scholarship",
                                             source_url="https://example.org", date_checked=date(2026, 11, 1))
        form = self.form("g.txt", TEXT, program=program.pk, scheme=other.pk)
        self.assertFalse(form.is_valid())
        self.assertIn("scheme", form.errors)


@override_settings(MEDIA_ROOT=MEDIA)
class IndexingServiceTests(TestCase):
    def setUp(self):
        self.scheme, self.program = make_program()

    def source(self, name="guide.txt", content=TEXT, **kw):
        return KnowledgeSource.objects.create(title="Guide", file=upload(name, content), **kw)

    def test_stub_mode_checks_the_file_but_keeps_it_pending(self):
        source = index_knowledge_source(self.source())
        self.assertEqual(source.status, "pending")
        self.assertGreater(source.chunk_count, 0)
        self.assertIn("RAG_MODE=live", source.error_message)

    @patch.dict(os.environ, {"RAG_MODE": "live"})
    @patch("ai.rag.indexing._live_store")
    @patch("ai.rag.indexing._live_embed", side_effect=lambda texts: [[0.0] * 3 for _ in texts])
    def test_live_mode_indexes_with_the_program_scope(self, _embed, store):
        source = index_knowledge_source(self.source(program=self.program, source_url="https://example.org/g.pdf"))
        self.assertEqual(source.status, "indexed")
        self.assertIsNotNone(source.indexed_at)
        doc = store.call_args.args[0]
        self.assertEqual(doc["id"], source.index_id)
        self.assertEqual(doc["program_slugs"], ["prg-d01"])
        self.assertEqual(doc["scheme_slug"], "daad")
        self.assertEqual(doc["url"], "https://example.org/g.pdf")

    @patch.dict(os.environ, {"RAG_MODE": "live"})
    @patch("ai.rag.indexing._live_embed", side_effect=RuntimeError("quota"))
    def test_provider_failure_is_recorded_not_raised(self, _embed):
        source = index_knowledge_source(self.source())
        self.assertEqual(source.status, "failed")
        self.assertIn("quota", source.error_message)

    def test_unreadable_file_is_failed_with_a_clear_message(self):
        source = index_knowledge_source(self.source(content=b"   "))
        self.assertEqual(source.status, "failed")
        self.assertIn("No text", source.error_message)


@override_settings(MEDIA_ROOT=MEDIA)
class AdminTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(email="admin@eligo.test", password="pw-12345678")
        self.student = User.objects.create_user(email="s@eligo.test", password="pw-12345678")
        self.add_url = reverse("admin:assistant_knowledgesource_add")

    def test_admin_upload_and_index_in_one_click(self):
        self.client.force_login(self.admin)
        r = self.client.post(self.add_url, {"title": "Guide", "file": upload("g.txt", TEXT), "_index": "1"}, follow=True)
        self.assertEqual(r.status_code, 200)
        source = KnowledgeSource.objects.get()
        self.assertEqual(source.uploaded_by, self.admin)
        self.assertGreater(source.chunk_count, 0)
        self.assertContains(r, "chunks")

    def test_admin_refuses_a_bad_file(self):
        self.client.force_login(self.admin)
        r = self.client.post(self.add_url, {"title": "Bad", "file": upload("g.exe", b"MZ")})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(KnowledgeSource.objects.exists())

    def test_bulk_action(self):
        self.client.force_login(self.admin)
        source = KnowledgeSource.objects.create(title="Guide", file=upload("g.txt", TEXT))
        self.client.post(reverse("admin:assistant_knowledgesource_changelist"),
                         {"action": "index_selected", "_selected_action": [source.pk]})
        source.refresh_from_db()
        self.assertGreater(source.chunk_count, 0)

    def test_delete_removes_the_file(self):
        self.client.force_login(self.admin)
        source = KnowledgeSource.objects.create(title="Guide", file=upload("g.txt", TEXT))
        path = source.file.path
        self.client.post(reverse("admin:assistant_knowledgesource_delete", args=[source.pk]), {"post": "yes"})
        self.assertFalse(KnowledgeSource.objects.exists())
        self.assertFalse(os.path.exists(path))

    def test_students_cannot_reach_the_upload(self):
        self.client.force_login(self.student)
        r = self.client.get(self.add_url)
        self.assertEqual(r.status_code, 302)
        self.assertIn("/admin/login/", r.url)


class ChatPageSprint3Tests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="s@eligo.test", password="pw-12345678")
        self.client.force_login(self.user)

    @patch("assistant.services.answer_question",
           return_value={"answer": "Je n'ai pas assez d'informations.", "citations": [], "found": False})
    def test_not_found_shows_the_fixed_message_and_no_citation(self, _):
        r = self.client.post(reverse("chat"), {"question": "Weather in Tunis?"})
        self.assertContains(r, "I don't know based on the available sources.")
        self.assertNotContains(r, "Sources</div>")

    def test_page_has_a_loading_state(self):
        r = self.client.get(reverse("chat"))
        self.assertContains(r, "chat-loading")
        self.assertContains(r, "Searching the sources")
