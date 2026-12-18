from django.urls import path

from . import views

urlpatterns = [
    path("start/<int:program_id>/", views.start, name="application_start"),
    path("<int:pk>/", views.detail, name="application_detail"),
    path("<int:pk>/items/<int:item_pk>/toggle/", views.toggle_item, name="application_item_toggle"),
    path("<int:pk>/status/", views.change_status, name="application_status"),
    path("", views.dashboard, name="application_list"),
]