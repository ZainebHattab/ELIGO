from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render

from programs.models import Program

from .models import ChatMessage
from .services import MAX_QUESTION_LENGTH, AssistantUnavailable, ask

HISTORY_LIMIT = 30


@login_required
def chat(request):
    program = None
    program_id = request.POST.get("program") or request.GET.get("program")
    if program_id:
        if not program_id.isdigit():
            program_id = None
        else:
            program = get_object_or_404(Program, pk=int(program_id))

    unavailable = False
    question = ""
    if request.method == "POST":
        question = request.POST.get("question", "").strip()
        if not question:
            messages.error(request, "Please type a question.")
        else:
            try:
                ask(request.user, question, program)
                question = ""
            except AssistantUnavailable:
                unavailable = True

    history = ChatMessage.objects.filter(user=request.user)
    if program:
        history = history.filter(program=program)
    # Last N messages, shown oldest first.
    history = list(history.order_by("-created_at")[:HISTORY_LIMIT])[::-1]

    return render(request, "assistant/chat.html", {
        "history": history,
        "program": program,
        "programs": Program.objects.all(),
        "unavailable": unavailable,
        "question": question,
        "max_length": MAX_QUESTION_LENGTH,
    })