from django.urls import path

from . import views

urlpatterns = [
    path("start/<int:program_id>/", views.start, name="application_start"),
    path("<int:pk>/", views.detail, name="application_detail"),
]