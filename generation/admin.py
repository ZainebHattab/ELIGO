from django.contrib import admin

from .models import GeneratedDocument


@admin.register(GeneratedDocument)
class GeneratedDocumentAdmin(admin.ModelAdmin):
    list_display = ("user", "kind", "program", "updated_at")
    list_filter = ("kind", "program__scheme")
    search_fields = ("user__email", "program__name")
    readonly_fields = ("created_at", "updated_at")
