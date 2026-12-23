"""Demo account for the final presentation (issue #32): python manage.py seed_demo

Creates (or resets) demo@eligo.tn with a complete profile, two applications in progress and one
generated letter. Run load_programs first. Safe to run again: the demo data is rebuilt each time.
Password: DEMO_PASSWORD env variable, or "Eligo-demo-2026" by default (change it on a public deploy).
"""
import os
from datetime import date

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from applications.models import Application
from applications.services import set_item_done, start_application
from generation.services import create_document
from profiles.models import Education, LanguageSkill, Profile
from programs.models import Program

DEMO_EMAIL = "demo@eligo.tn"
DEFAULT_PASSWORD = "Eligo-demo-2026"

PROFILE = {
    "date_of_birth": date(2003, 4, 12), "nationalities": ["TN"], "country_of_residence": "TN",
    "months_resident_in_germany": 0, "master_started_in_germany": False, "hungarian_status_flags": [],
    "current_level": "engineering_cycle", "year_of_study": 3, "post_bac_years_completed": 5,
    "expected_graduation": date(2027, 6, 30), "enrollment_mode": "full_time", "institution_type": "private",
    "institution_country": "TN", "class_rank_percentile": 15,
    "field_of_study": "engineering_technology", "subfield": "data_science_ai",
    "specialization": "Data science and artificial intelligence (SDIA)",
    "highest_degree": "bachelor", "first_degree_date": date(2024, 7, 1), "highest_degree_date": date(2024, 7, 1),
    "gpa_value": 14.6, "gpa_scale": "20",
    "work_experience_months": 6, "work_experience_hours_post_degree": 960,
    "previous_awards": [], "rejected_applications": [],
    "work_study_contract": False, "supervisor_status": "contacted", "joint_supervision_agreement": False,
    "pfe_agreement": True, "target_degree_level": "master",
    "interests": ["machine learning", "NLP", "data engineering"],
    "target_countries": ["DE", "FR", "HU"], "target_opportunity_types": ["scholarship"],
    "consent_ai_processing": True,
}


class Command(BaseCommand):
    help = "Create or reset the demo student account used in the presentation."

    @transaction.atomic
    def handle(self, *args, **options):
        programs = {p.slug: p for p in Program.objects.all()}
        if not programs:
            raise CommandError("No programs loaded. Run: python manage.py load_programs")

        User = get_user_model()
        User.objects.filter(email=DEMO_EMAIL).delete()  # rebuild from scratch, cascades to everything
        user = User.objects.create_user(
            email=DEMO_EMAIL, password=os.environ.get("DEMO_PASSWORD", DEFAULT_PASSWORD),
            first_name="Yasmine", last_name="Demo",
        )
        profile = Profile.objects.create(user=user, **PROFILE)
        Education.objects.create(profile=profile, degree="Bachelor in Computer Science", institution="TEK-UP University", year=2024)
        LanguageSkill.objects.create(profile=profile, language="ar", cefr_level="native")
        LanguageSkill.objects.create(profile=profile, language="fr", cefr_level="C1", certificate_type="delf", certificate_score=78, certificate_date=date(2025, 5, 20))
        LanguageSkill.objects.create(profile=profile, language="en", cefr_level="B2", certificate_type="ielts", certificate_score=6.5, certificate_date=date(2025, 11, 8))

        # Two applications in progress: one half done, one just started.
        started = []
        for slug, ticks in (("prg-d01", 1), ("prg-s01", 0)):
            program = programs.get(slug) or next(iter(programs.values()))
            application, _ = start_application(user, program)
            for item in application.items.all()[:ticks]:
                set_item_done(item, True)
            started.append(application)
        if len(programs) > 2 and (done := programs.get("prg-e01")):
            application, _ = start_application(user, done)
            application.status = Application.Status.SUBMITTED
            application.save(update_fields=["status"])

        create_document(user, started[0].program, "letter")

        self.stdout.write(self.style.SUCCESS(
            f"Demo account ready: {DEMO_EMAIL} / "
            f"{'(DEMO_PASSWORD)' if os.environ.get('DEMO_PASSWORD') else DEFAULT_PASSWORD}"
        ))
