from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from programs.models import Program

from .models import Application
from .services import start_application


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
def detail(request, pk):
    # Filtering on the user: another student's application gives a 404.
    # TEMPORARY page, replaced by the real tracker in D3.
    application = get_object_or_404(Application.objects.select_related("program"), pk=pk, user=request.user)
    return render(request, "applications/detail.html", {"application": application, "items": application.items.all()})