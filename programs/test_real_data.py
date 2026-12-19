from __future__ import annotations

import re
from pathlib import Path

from django.conf import settings
from django.test import TestCase

from .loader import load_all
from .models import Program, RequiredDocument

DATA = Path(settings.BASE_DIR) / "ai" / "data"
SUFFIX = re.compile(r"\[source: [a-z0-9_]+(, p\.[\d, \-]+)?, checked \d{4}-\d{2}-\d{2}\]$")


class RealDataDocumentsTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        load_all(
            DATA / "schemes_draft.yaml",
            DATA / "programs_draft.yaml",
            DATA / "ELIGO_criteria_engine_export.csv",
        )

    def test_every_program_has_a_checklist(self) -> None:
        for program in Program.objects.all():
            scheme_docs = RequiredDocument.objects.filter(scheme=program.scheme, program__isnull=True).count()
            self.assertGreater(scheme_docs + program.documents.count(), 0, program.slug)

    def test_sourced_notes_are_well_formed(self) -> None:
        sourced = RequiredDocument.objects.filter(note__contains="[source:")
        self.assertGreater(sourced.count(), 0)
        for doc in sourced:
            self.assertRegex(doc.note, SUFFIX, doc.name)