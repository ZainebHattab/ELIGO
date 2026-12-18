from datetime import date

from django.conf import settings
from django.db import models
from django.db.models import Count, Q

from programs.models import Program


class Application(models.Model):
    class Status(models.TextChoices):
        PREPARING = "preparing", "Preparing"
        SUBMITTED = "submitted", "Submitted"
        RESULT_RECEIVED = "result_received", "Result received"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="applications")
    program = models.ForeignKey(Program, on_delete=models.PROTECT, related_name="applications")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PREPARING)
    reminder_sent_on = models.DateField(null=True, blank=True, help_text="Last day a deadline reminder was emailed.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "program"], name="one_application_per_user_and_program"),
        ]

    def progress(self) -> tuple[int, int]:
        """(done items, total items)."""
        counts = self.items.aggregate(total=Count("id"), done=Count("id", filter=Q(is_done=True)))
        return counts["done"], counts["total"]

    @property
    def progress_percent(self) -> int:
        done, total = self.progress()
        return round(100 * done / total) if total else 0

    @property
    def deadline(self) -> date | None:
        return self.program.next_deadline()

    def days_left(self, today: date | None = None) -> int | None:
        """Days until the deadline (0 = today, negative = passed), None if the deadline is unknown."""
        deadline = self.program.next_deadline(today)
        if deadline is None:
            return None
        return (deadline - (today or date.today())).days

    @property
    def is_closed(self) -> bool:
        days = self.days_left()
        return days is not None and days < 0

    @property
    def is_active(self) -> bool:
        """Still being prepared: the only state that gets reminders."""
        return self.status == self.Status.PREPARING

    def __str__(self) -> str:
        return f"{self.user} - {self.program}"


class ChecklistItem(models.Model):
    class Origin(models.TextChoices):
        SCHEME = "scheme", "Scheme"
        PROGRAM = "program", "Program"

    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="items")
    name = models.CharField(max_length=255)
    note = models.TextField(blank=True)
    origin = models.CharField(max_length=10, choices=Origin.choices)
    is_done = models.BooleanField(default=False)
    done_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["application", "origin", "name"], name="unique_item_per_application"),
        ]

    def __str__(self) -> str:
        return self.name