from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from programs.models import Program

from .models import Application, ChecklistItem
from .services import applications_by_deadline, set_item_done, set_status, start_application


def _own_application(request, pk):
    # Filtering on the user: another student's application gives a 404, never a 403 that leaks it exists.
    return get_object_or_404(Application.objects.select_related("program", "program__scheme"), pk=pk, user=request.user)


@login_required
@require_POST
def start(request, program_id):
    program = get_object_or_404(Program, pk=program_id)
    application, created = start_application(request.user, program)
    if created:
        messages.success(request, "Application started. Your checklist is ready.")
    else:
        messages.info(request, "You already started this application.")
    return redirect("application_detail", pk=application.pk)


@login_required
def application_list(request):
    return render(request, "applications/list.html", {"applications": applications_by_deadline(request.user)})


@login_required
def detail(request, pk):
    application = _own_application(request, pk)
    return render(request, "applications/detail.html", {
        "application": application,
        "items": application.items.all(),
        "statuses": Application.Status.choices,
    })


@login_required
@require_POST
def toggle_item(request, pk, item_id):
    application = _own_application(request, pk)
    item = get_object_or_404(ChecklistItem, pk=item_id, application=application)
    set_item_done(item, request.POST.get("done") == "on")
    if request.headers.get("HX-Request"):
        # HTMX: only the progress block is re-rendered, the checkbox already shows its new state.
        return render(request, "applications/_progress.html", {"application": application})
    return redirect("application_detail", pk=application.pk)


@login_required
@require_POST
def change_status(request, pk):
    application = _own_application(request, pk)
    try:
        set_status(application, request.POST.get("status", ""))
    except ValueError:
        messages.error(request, "Unknown status.")
    else:
        messages.success(request, f"Status changed to {application.get_status_display()}.")
    return redirect("application_detail", pk=application.pk)
