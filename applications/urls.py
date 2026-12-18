from django.urls import path

from . import views

urlpatterns = [
    path("", views.application_list, name="application_list"),
    path("start/<int:program_id>/", views.start, name="application_start"),
    path("<int:pk>/", views.detail, name="application_detail"),
    path("<int:pk>/items/<int:item_id>/toggle/", views.toggle_item, name="application_toggle_item"),
    path("<int:pk>/status/", views.change_status, name="application_status"),
]
