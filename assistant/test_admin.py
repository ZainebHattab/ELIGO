from __future__ import annotations

import tempfile
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from . import knowledge
from .models import KnowledgeSource

MEDIA = tempfile.mkdtemp()
User = get_user_model()
ADD_URL = "admin:assistant_knowledgesource_add"


def txt(name: str = "rules.txt", content: bytes = b"The deadline is 3 March."):
    return SimpleUploadedFile(name, content)


@override_settings(MEDIA_ROOT=MEDIA)
class KnowledgeAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_superuser("staff@example.com", "pw-12345-x")
        cls.student = User.objects.create_user("student@example.com", "pw-12345-x")

    def post_add(self, **extra):
        data = {"title": "Rules", "file": txt(), "program": "", **extra}
        return self.client.post(reverse(ADD_URL), data)

    def test_anonymous_is_redirected_to_login(self):
        response = self.client.get(reverse(ADD_URL))
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response["Location"])

    def test_student_cannot_upload(self):
        self.client.force_login(self.student)
        response = self.post_add()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(KnowledgeSource.objects.count(), 0)

    def test_staff_upload_is_indexed(self):
        self.client.force_login(self.staff)
        with mock.patch.object(knowledge, "run_indexer", return_value={"chunks": 2}) as indexer:
            self.post_add()
        source = KnowledgeSource.objects.get()
        self.assertEqual((source.status, source.chunk_count, source.uploaded_by), ("indexed", 2, self.staff))
        indexer.assert_called_once()

    def test_invalid_file_creates_nothing(self):
        self.client.force_login(self.staff)
        with mock.patch.object(knowledge, "run_indexer") as indexer:
            response = self.client.post(reverse(ADD_URL), {"title": "Bad", "file": txt("a.docx", b"x"), "program": ""})
        self.assertContains(response, "Only PDF and TXT")
        self.assertEqual(KnowledgeSource.objects.count(), 0)
        indexer.assert_not_called()

    def test_indexing_failure_keeps_the_source_as_failed(self):
        self.client.force_login(self.staff)
        with mock.patch.object(knowledge, "run_indexer", side_effect=ValueError("Unknown program id 9.")):
            self.post_add()
        source = KnowledgeSource.objects.get()
        self.assertEqual((source.status, source.error_message), ("failed", "Unknown program id 9."))

    def test_delete_removes_chunks_and_file(self):
        self.client.force_login(self.staff)
        with mock.patch.object(knowledge, "run_indexer", return_value={"chunks": 1}):
            self.post_add()
        source = KnowledgeSource.objects.get()
        path, pk = source.file.path, source.pk
        with mock.patch.object(knowledge, "run_deleter") as deleter:
            self.client.post(
                reverse("admin:assistant_knowledgesource_delete", args=[pk]), {"post": "yes"})
        deleter.assert_called_once_with(pk)
        self.assertEqual(KnowledgeSource.objects.count(), 0)
        with self.assertRaises(FileNotFoundError):
            open(path)

    def test_reindex_action(self):
        self.client.force_login(self.staff)
        source = KnowledgeSource.objects.create(title="Rules", file=txt())
        with mock.patch.object(knowledge, "run_indexer", return_value={"chunks": 5}):
            self.client.post(reverse("admin:assistant_knowledgesource_changelist"),
                             {"action": "reindex", "_selected_action": [source.pk]})
        source.refresh_from_db()
        self.assertEqual((source.status, source.chunk_count), ("indexed", 5))
