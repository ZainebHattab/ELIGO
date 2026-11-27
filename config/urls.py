from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView
from programs import views as program_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", TemplateView.as_view(template_name="home.html"), name="home"),
    path("profile/", include("profiles.urls")),
    path("programs/", include("programs.urls")),
    path("matches/", program_views.matches, name="matches"),
]