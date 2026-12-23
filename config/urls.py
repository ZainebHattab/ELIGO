from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", TemplateView.as_view(template_name="home.html"), name="home"),
    path("profile/", include("profiles.urls")),
    path("programs/", include("programs.urls")),
    path("matches/", include("matching.urls")),
    path("applications/", include("applications.urls")),
    path("assistant/", include("assistant.urls")),
    path("documents/", include("generation.urls")),
]