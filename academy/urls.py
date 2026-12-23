from django.urls import path

app_name = "academy"

from . import views

urlpatterns = [
    path("", views.mundo_list, name="list"),
    path("solicitudes/mentor/", views.mentor_requests, name="mentor_requests"),
    path("solicitudes/<int:request_id>/retirar/", views.withdraw_request, name="withdraw_request"),
    path("<slug:slug>/", views.mundo_detail, name="detail"),
    path("<slug:slug>/leccion/<int:lesson_id>/", views.lesson_detail, name="lesson"),
]
