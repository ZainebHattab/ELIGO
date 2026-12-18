from django.conf import settings
from django.db import models

from programs.models import FundingScheme, Program


class KnowledgeSource(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        INDEXED = "indexed", "Indexed"
        FAILED = "failed", "Failed"

    title = models.CharField(max_length=255)
    file = models.FileField(upload_to="knowledge_sources/")
    source_url = models.URLField(blank=True, help_text="Official page or PDF link, shown in the assistant's citations.")
    scheme = models.ForeignKey(
        FundingScheme, null=True, blank=True, on_delete=models.SET_NULL, related_name="knowledge_sources",
        help_text="For a scheme-wide document (all its programs). Ignored when a program is chosen.",
    )
    program = models.ForeignKey(
        Program, null=True, blank=True, on_delete=models.SET_NULL, related_name="knowledge_sources",
        help_text="For a document about one program only.",
    )
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    uploaded_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    chunk_count = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    indexed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-uploaded_at"]

    @property
    def index_id(self) -> str:
        """The source_id under which its chunks are stored in rag_chunk."""
        return f"upload-{self.pk}"

    def __str__(self) -> str:
        return self.title


class ChatMessage(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_messages")
    program = models.ForeignKey(Program, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    question = models.TextField()
    answer = models.TextField()
    citations = models.JSONField(default=list, blank=True)
    found = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["user", "created_at"])]

    def __str__(self) -> str:
        return f"{self.user}: {self.question[:40]}"