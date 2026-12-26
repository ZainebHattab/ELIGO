from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import DeleteAccountForm, RegisterForm


def register(request):
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("profile_edit")
    else:
        form = RegisterForm()
    return render(request, "accounts/form.html", {"form": form, "title": "Create your account", "button": "Register"})


@login_required
def delete_account(request):
    """Confirm, delete the user (profile, applications, chat, documents cascade), log out (#11)."""
    user = request.user
    form = DeleteAccountForm(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        logout(request)
        user.delete()
        messages.success(request, "Your account and all your data have been deleted.")
        return redirect("home")
    counts = {
        "applications": user.applications.count(),
        "messages": user.chat_messages.count(),
        "documents": user.generated_documents.count(),
    }
    return render(request, "accounts/delete.html", {"form": form, "counts": counts})
