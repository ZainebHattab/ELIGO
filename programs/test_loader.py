import tempfile
from pathlib import Path

from django.test import TestCase

from .loader import load_all
from .models import EligibilityCriterion, Program, RequiredDocument

SCHEMES = """schemes:
  - {slug: sh, name: SH, operator: SH, type: scholarship, tracks: [phd], source_url: "https://x.org", date_checked: 2026-11-10}
"""
PROGRAMS = """programs:
  - slug: prg-s07
    name: PhD
    scheme_slug: sh
    country: HU
    opportunity_type: scholarship
    track: phd
    degree_level_offered: phd
    deadline_rounds: [2026-11-15]
    source_url: "https://x.org"
    date_checked: 2026-11-09
    required_documents: ["Doc A"]
criteria:
  - {id: PRG-X, program_slug: prg-s07, scope: program, scheme_slug: sh, track: phd,
     field: field_of_study, operator: eq, value: engineering_technology, strength: hard}
"""
HEADER = "id,scheme_slug,track,scope,applies_to,field,operator,value,strength,cycle,to_verify,note,source,date_checked\n"
CSV = HEADER + (
    'S-P01,sh,phd,scheme,all programs of scheme+track,nationalities,contains,"""TN""",hard,c,no,,src,2026-10-25\n'
    'S-P10,sh,phd,program,all programs of scheme+track,supervisor_status,neq,"""none""",hard,c,no,,src,2026-10-25\n'
    'E-P05,sh,phd,program,variant:36m,previous_awards,not_contains,"""x""",hard,c,no,,src,2026-10-25\n'
)


class LoaderTests(TestCase):
    def _load(self):
        tmp = Path(tempfile.mkdtemp())
        paths = []
        for name, text in (("s.yaml", SCHEMES), ("p.yaml", PROGRAMS), ("c.csv", CSV)):
            (tmp / name).write_text(text, encoding="utf-8")
            paths.append(tmp / name)
        return load_all(*paths)

    def test_loads_and_attaches(self):
        report = self._load()
        self.assertEqual((report.schemes, report.programs, report.criteria, report.documents), (1, 1, 3, 1))
        self.assertEqual(len(report.warnings), 1)
        s10 = EligibilityCriterion.objects.get(code="S-P10")
        self.assertEqual((s10.scope, s10.program.slug), ("program", "prg-s07"))
        self.assertIsNone(EligibilityCriterion.objects.get(code="S-P01").program)
        self.assertEqual(s10.value, "none")

    def test_rerun_creates_no_duplicates(self):
        self._load()
        self._load()
        self.assertEqual(EligibilityCriterion.objects.count(), 3)
        self.assertEqual(Program.objects.count(), 1)
        self.assertEqual(Program.objects.get().documents.count(), 1)
        self.assertEqual(Program.objects.get().deadline_rounds, ["2026-11-15"])

SCHEMES_HEAD = (
    "schemes:\n  - {slug: sh, name: SH, operator: SH, type: scholarship, tracks: [phd], "
    'source_url: "https://x.org", date_checked: 2026-11-10}\n'
)
SCHEME_WITH_DOCS = SCHEMES_HEAD.rstrip("}\n") + """,
     required_documents: [Passport, {name: CV, note: "max 2 pages", source: src1, page: 9}]}
"""
MANIFEST = "- {id: src1, date_checked: 2026-12-15}\n"
PROGRAM_WITH_DOC = PROGRAMS.split("criteria:")[0].replace('["Doc A"]', '["Prog doc"]')


class DocumentLoaderTests(TestCase):
    def _load(self, schemes: str = SCHEME_WITH_DOCS, manifest: str = MANIFEST):
        tmp = Path(tempfile.mkdtemp())
        files = {"s.yaml": schemes, "p.yaml": PROGRAM_WITH_DOC, "c.csv": HEADER, "m.yaml": manifest}
        for name, text in files.items():
            (tmp / name).write_text(text, encoding="utf-8")
        return load_all(tmp / "s.yaml", tmp / "p.yaml", tmp / "c.csv", tmp / "m.yaml")

    def test_scheme_documents_have_no_program_and_a_source_note(self):
        report = self._load()
        self.assertEqual(report.documents, 3)
        scheme_docs = RequiredDocument.objects.filter(program__isnull=True)
        self.assertEqual(scheme_docs.count(), 2)
        cv = scheme_docs.get(name="CV")
        self.assertEqual(cv.note, "max 2 pages [source: src1, p.9, checked 2026-12-15]")
        self.assertEqual(RequiredDocument.objects.get(name="Prog doc").program.slug, "prg-s07")

    def test_rerun_creates_no_duplicates(self):
        self._load()
        self._load()
        self.assertEqual(RequiredDocument.objects.count(), 3)

    def test_removing_a_scheme_document_keeps_program_documents(self):
        self._load()
        self._load(schemes=SCHEMES_HEAD.rstrip("}\n") + ", required_documents: [Passport]}\n")
        self.assertEqual(RequiredDocument.objects.filter(program__isnull=True).count(), 1)
        self.assertEqual(RequiredDocument.objects.filter(program__isnull=False).count(), 1)

    def test_scheme_without_the_key_is_left_untouched(self):
        self._load()
        self._load(schemes=SCHEMES_HEAD)
        self.assertEqual(RequiredDocument.objects.filter(program__isnull=True).count(), 2)

    def test_unknown_source_is_an_error(self):
        bad = SCHEMES_HEAD.rstrip("}\n") + ", required_documents: [{name: CV, source: nope}]}\n"
        with self.assertRaises(ValueError):
            self._load(schemes=bad)

    def test_note_over_300_characters_is_an_error(self):
        long_note = "x" * 290
        bad = SCHEMES_HEAD.rstrip("}\n") + f', required_documents: [{{name: CV, note: "{long_note}", source: src1}}]}}\n'
        with self.assertRaises(ValueError):
            self._load(schemes=bad)