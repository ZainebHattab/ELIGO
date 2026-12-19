from __future__ import annotations

from django import forms
from django.contrib import admin, messages
from django.core.files.uploadedfile import UploadedFile

from .knowledge import index_knowledge_source, validate_upload
from .models import KnowledgeSource

REINDEX_FIELDS = {"file", "program", "title"}


class KnowledgeSourceForm(forms.ModelForm):
    class Meta:
        model = KnowledgeSource
        fields = ("title", "file", "program")

    def clean_file(self):
        file = self.cleaned_data["file"]
        if isinstance(file, UploadedFile):  # a new upload (not the stored file of an edit)
            validate_upload(file)
        return file


@admin.register(KnowledgeSource)
class KnowledgeSourceAdmin(admin.ModelAdmin):
    form = KnowledgeSourceForm
    list_display = ("title", "program", "status", "chunk_count", "uploaded_by", "uploaded_at")
    list_filter = ("status",)
    search_fields = ("title",)
    list_select_related = ("program", "uploaded_by")
    fields = ("title", "file", "program", "status", "chunk_count", "error_message", "uploaded_by", "uploaded_at")
    readonly_fields = ("status", "chunk_count", "error_message", "uploaded_by", "uploaded_at")
    actions = ["reindex"]

    def save_model(self, request, obj, form, change):
        if not change:
            obj.uploaded_by = request.user
        super().save_model(request, obj, form, change)
        if change and not REINDEX_FIELDS & set(form.changed_data):
            return
        if index_knowledge_source(obj):
            messages.success(request, f"Indexed {obj.chunk_count} chunks. The file is now searchable in the chat.")
        else:
            messages.error(request, f"Indexing failed: {obj.error_message}")

    @admin.action(description="Re-index selected sources")
    def reindex(self, request, queryset):
        done = sum(index_knowledge_source(source) for source in queryset)
        failed = queryset.count() - done
        if done:
            messages.success(request, f"{done} source(s) re-indexed.")
        if failed:
            messages.error(request, f"{failed} source(s) failed. See the status column.")
