from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from programs.models import Program

from .models import Application, ChecklistItem
from .services import deadline_info, set_item_done, set_status, start_application,dashboard_rows


def _own_application(request: HttpRequest, pk: int) -> Application:
    """The application of the logged-in user, or 404 (never another student's)."""
    return get_object_or_404(Application.objects.select_related("program"), pk=pk, user=request.user)


@login_required
@require_POST
def start(request: HttpRequest, program_id: int) -> HttpResponse:
    program = get_object_or_404(Program, pk=program_id)
    application, created = start_application(request.user, program)
    if created:
        messages.success(request, "Application started. Your checklist is ready.")
    else:
        messages.info(request, "You already started this application.")
    return redirect("application_detail", pk=application.pk)


@login_required
def detail(request: HttpRequest, pk: int) -> HttpResponse:
    application = _own_application(request, pk)
    done, total = application.progress()
    return render(request, "applications/detail.html", {
        "application": application,
        "items": application.items.all(),
        "done": done,
        "total": total,
        "percent": application.progress_percent,
        "info": deadline_info(application.program),
        "statuses": Application.Status.choices,
    })


@login_required
@require_POST
def toggle_item(request: HttpRequest, pk: int, item_pk: int) -> HttpResponse:
    application = _own_application(request, pk)
    item = get_object_or_404(ChecklistItem, pk=item_pk, application=application)
    set_item_done(item, request.POST.get("done") == "1")
    return redirect("application_detail", pk=application.pk)


@login_required
@require_POST
def change_status(request: HttpRequest, pk: int) -> HttpResponse:
    application = _own_application(request, pk)
    status = request.POST.get("status", "")
    if status in Application.Status.values:
        set_status(application, status)
    else:
        messages.error(request, "Unknown status.")
    return redirect("application_detail", pk=application.pk)

@login_required
def dashboard(request: HttpRequest) -> HttpResponse:
    return render(request, "applications/dashboard.html", {"rows": dashboard_rows(request.user)})