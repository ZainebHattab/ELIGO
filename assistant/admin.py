from django.contrib import admin, messages
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.html import format_html

from .forms import KnowledgeSourceForm
from .models import ChatMessage, KnowledgeSource
from .services import delete_knowledge_source, index_knowledge_source


def _report(request, source):
    if source.status == KnowledgeSource.Status.INDEXED:
        messages.success(request, f"{source.title}: indexed, {source.chunk_count} chunks. It is now searchable.")
    elif source.status == KnowledgeSource.Status.PENDING:
        messages.warning(request, f"{source.title}: {source.chunk_count} chunks. {source.error_message}")
    else:
        messages.error(request, f"{source.title}: {source.error_message}")


@admin.register(KnowledgeSource)
class KnowledgeSourceAdmin(admin.ModelAdmin):
    form = KnowledgeSourceForm
    list_display = ("title", "program", "scheme", "status_badge", "chunk_count", "uploaded_at")
    list_filter = ("status", "scheme", "program")
    search_fields = ("title",)
    readonly_fields = ("status", "chunk_count", "error_message", "indexed_at", "uploaded_by", "uploaded_at")
    actions = ["index_selected"]
    change_form_template = "admin/assistant/knowledgesource/change_form.html"
    fieldsets = (
        (None, {"fields": ("title", "file", "source_url")}),
        ("Scope", {"fields": ("scheme", "program"), "description": "Leave both empty for a general document."}),
        ("Indexing", {"fields": ("status", "chunk_count", "error_message", "indexed_at", "uploaded_by", "uploaded_at")}),
    )

    @admin.display(description="Status", ordering="status")
    def status_badge(self, obj):
        colors = {"indexed": "#1d8a57", "pending": "#c2790b", "failed": "#b94a4a"}
        return format_html('<b style="color:{}">{}</b>', colors.get(obj.status, "#333"), obj.get_status_display())

    def save_model(self, request, obj, form, change):
        if not change:
            obj.uploaded_by = request.user
        elif "file" in form.changed_data:  # a new file must be indexed again
            obj.status, obj.chunk_count, obj.indexed_at = KnowledgeSource.Status.PENDING, 0, None
        super().save_model(request, obj, form, change)

    def response_add(self, request, obj, post_url_continue=None):
        if "_index" in request.POST:
            _report(request, index_knowledge_source(obj))
            return redirect(reverse("admin:assistant_knowledgesource_change", args=[obj.pk]))
        return super().response_add(request, obj, post_url_continue)

    def response_change(self, request, obj):
        if "_index" in request.POST:
            _report(request, index_knowledge_source(obj))
            return redirect(reverse("admin:assistant_knowledgesource_change", args=[obj.pk]))
        return super().response_change(request, obj)

    @admin.action(description="Index selected sources")
    def index_selected(self, request, queryset):
        for source in queryset:
            _report(request, index_knowledge_source(source))

    def delete_model(self, request, obj):
        delete_knowledge_source(obj)

    def delete_queryset(self, request, queryset):
        for source in queryset:
            delete_knowledge_source(source)


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ("user", "program", "short_question", "found", "created_at")
    list_filter = ("found", "program")
    search_fields = ("user__email", "question")
    readonly_fields = ("user", "program", "question", "answer", "citations", "found", "created_at")

    @admin.display(description="Question")
    def short_question(self, obj):
        return obj.question[:80]

    def has_add_permission(self, request):
        return False
