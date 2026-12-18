from django.contrib import admin

from .models import Application, ChecklistItem


class ChecklistItemInline(admin.TabularInline):
    model = ChecklistItem
    extra = 0
    fields = ("name", "origin", "note", "is_done", "done_at")
    readonly_fields = ("done_at",)


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("user", "program", "status", "progress_display", "created_at")
    list_filter = ("status", "program__scheme")
    search_fields = ("user__email", "program__name")
    autocomplete_fields = ()
    readonly_fields = ("created_at", "updated_at", "reminder_sent_on")
    inlines = [ChecklistItemInline]

    @admin.display(description="Progress")
    def progress_display(self, obj):
        done, total = obj.progress()
        return f"{done}/{total}"
