from __future__ import annotations

import tempfile
from unittest import mock

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from ai.rag.extract import ExtractionError

from . import knowledge
from .models import KnowledgeSource

MEDIA = tempfile.mkdtemp()


def upload(name: str = "rules.txt", content: bytes = b"Hello deadline"):
    return SimpleUploadedFile(name, content)


class ValidateUploadTests(TestCase):
    def test_accepts_txt_and_pdf(self):
        knowledge.validate_upload(upload("a.txt"))
        knowledge.validate_upload(upload("a.PDF", b"%PDF-1.7 rest"))

    def test_rejects_other_extension(self):
        with self.assertRaisesMessage(ValidationError, "Only PDF and TXT"):
            knowledge.validate_upload(upload("a.docx"))

    def test_rejects_fake_pdf(self):
        with self.assertRaisesMessage(ValidationError, "not a real PDF"):
            knowledge.validate_upload(upload("a.pdf", b"just text"))

    def test_rejects_binary_txt(self):
        with self.assertRaisesMessage(ValidationError, "not a text file"):
            knowledge.validate_upload(upload("a.txt", b"ab\x00cd"))

    def test_rejects_too_large(self):
        with mock.patch.object(knowledge, "MAX_UPLOAD_BYTES", 5):
            with self.assertRaisesMessage(ValidationError, "larger than"):
                knowledge.validate_upload(upload("a.txt", b"123456"))

    def test_file_position_is_reset(self):
        f = upload("a.txt", b"Hello")
        knowledge.validate_upload(f)
        self.assertEqual(f.read(), b"Hello")


@override_settings(MEDIA_ROOT=MEDIA)
class IndexKnowledgeSourceTests(TestCase):
    def make(self) -> KnowledgeSource:
        return KnowledgeSource.objects.create(title="Rules", file=upload())

    def test_success_sets_indexed_and_count(self):
        source = self.make()
        with mock.patch.object(knowledge, "run_indexer", return_value={"chunks": 3}) as indexer:
            self.assertTrue(knowledge.index_knowledge_source(source))
        source.refresh_from_db()
        self.assertEqual((source.status, source.chunk_count, source.error_message), ("indexed", 3, ""))
        args = indexer.call_args.args
        self.assertEqual((args[0], args[2], args[3]), (source.pk, None, "Rules"))

    def test_extraction_error_shows_its_message(self):
        source = self.make()
        with mock.patch.object(knowledge, "run_indexer", side_effect=ExtractionError("No text found.")):
            self.assertFalse(knowledge.index_knowledge_source(source))
        source.refresh_from_db()
        self.assertEqual((source.status, source.error_message), ("failed", "No text found."))

    def test_unexpected_error_gives_generic_message(self):
        source = self.make()
        with mock.patch.object(knowledge, "run_indexer", side_effect=RuntimeError("quota 429")):
            self.assertFalse(knowledge.index_knowledge_source(source))
        source.refresh_from_db()
        self.assertEqual(source.status, "failed")
        self.assertNotIn("429", source.error_message)

    def test_failed_reindex_keeps_chunk_count(self):
        source = self.make()
        with mock.patch.object(knowledge, "run_indexer", return_value={"chunks": 4}):
            knowledge.index_knowledge_source(source)
        with mock.patch.object(knowledge, "run_indexer", side_effect=RuntimeError("x")):
            knowledge.index_knowledge_source(source)
        source.refresh_from_db()
        self.assertEqual((source.status, source.chunk_count), ("failed", 4))

    def test_remove_deletes_chunks_and_file(self):
        source = self.make()
        path = source.file.path
        with mock.patch.object(knowledge, "run_deleter") as deleter:
            knowledge.remove_knowledge_source_data(source)
        deleter.assert_called_once_with(source.pk)
        with self.assertRaises(FileNotFoundError):
            open(path)

    def test_remove_never_raises_when_deleter_fails(self):
        source = self.make()
        with mock.patch.object(knowledge, "run_deleter", side_effect=RuntimeError("db down")):
            knowledge.remove_knowledge_source_data(source)
