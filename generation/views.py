from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from programs.models import Program

from .models import GeneratedDocument
from .services import (
    ConsentRequired, GenerationUnavailable, create_document, has_ai_consent, render_pdf, sections_from_post,
)


def _own_document(request, pk):
    return get_object_or_404(GeneratedDocument.objects.select_related("program", "program__scheme"), pk=pk, user=request.user)


@login_required
def document_list(request):
    selected = request.GET.get("program")
    return render(request, "generation/list.html", {
        "documents": request.user.generated_documents.select_related("program"),
        "programs": Program.objects.select_related("scheme").order_by("scheme__name", "name"),
        "selected": int(selected) if selected and selected.isdigit() else None,
        "consent": has_ai_consent(request.user),
        "kinds": GeneratedDocument.Kind.choices,
    })


@login_required
@require_POST
def create(request):
    program = get_object_or_404(Program, pk=request.POST.get("program") or 0)
    kind = request.POST.get("kind", "")
    if kind not in GeneratedDocument.Kind.values:
        messages.error(request, "Choose a letter or a CV.")
        return redirect("document_list")
    try:
        document = create_document(request.user, program, kind)
    except ConsentRequired:
        messages.error(request, "Generation is off because you have not agreed to AI processing. "
                                "Tick the consent box in your profile to use it.")
        return redirect("document_list")
    except GenerationUnavailable:
        messages.error(request, "The generator is temporarily unavailable or took too long. Please try again in a few minutes.")
        return redirect(f"{reverse('document_list')}?program={program.pk}")
    messages.success(request, f"{document.get_kind_display()} generated. Review it and fill in every [bracketed] part.")
    return redirect("document_edit", pk=document.pk)


@login_required
def edit(request, pk):
    document = _own_document(request, pk)
    if request.method == "POST":
        document.heading = request.POST.get("heading", "").strip()[:150]
        if document.kind == GeneratedDocument.Kind.LETTER:
            document.text = request.POST.get("text", "")
        else:
            document.sections = sections_from_post(request.POST.getlist("section_title"), request.POST.getlist("section_lines"))
        document.save()
        messages.success(request, "Saved.")
        return redirect("document_edit", pk=document.pk)
    return render(request, "generation/edit.html", {
        "doc": document,
        "sections": [
            {"title": s.get("title", ""), "body": "\n".join(s.get("lines", [])), "rows": max(2, sum(1 + len(line) // 90 for line in s.get("lines", [])) + 1)}
            for s in document.sections
        ],
        "has_placeholders": "[" in (document.text + str(document.sections) + document.heading),
    })


@login_required
def pdf(request, pk):
    document = _own_document(request, pk)
    filename = slugify(f"{document.kind} {document.program.name if document.program else ''}")[:80] or "document"
    response = HttpResponse(render_pdf(document), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}.pdf"'
    return response


@login_required
@require_POST
def delete(request, pk):
    document = _own_document(request, pk)
    document.delete()
    messages.success(request, "Document deleted.")
    return redirect("document_list")
