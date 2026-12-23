from django.conf import settings
from django.db import models

from programs.models import Program


class GeneratedDocument(models.Model):
    """A motivation letter or a CV generated for one program, then edited by the student."""

    class Kind(models.TextChoices):
        LETTER = "letter", "Motivation letter"
        CV = "cv", "CV"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="generated_documents")
    program = models.ForeignKey(Program, null=True, blank=True, on_delete=models.SET_NULL, related_name="generated_documents")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    heading = models.CharField(max_length=150, blank=True, help_text="Name shown at the top of the CV or under the letter.")
    text = models.TextField(blank=True, help_text="Letter body.")
    sections = models.JSONField(default=list, blank=True, help_text='CV: [{"title": "...", "lines": ["..."]}]')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    @property
    def title(self) -> str:
        target = self.program.name if self.program else "deleted program"
        return f"{self.get_kind_display()} - {target}"

    def __str__(self) -> str:
        return f"{self.user} - {self.title}"
