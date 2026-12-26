from django.urls import path

from . import views

urlpatterns = [
    path("", views.document_list, name="document_list"),
    path("new/", views.create, name="document_create"),
    path("<int:pk>/", views.edit, name="document_edit"),
    path("<int:pk>/pdf/", views.pdf, name="document_pdf"),
    path("<int:pk>/delete/", views.delete, name="document_delete"),
]
