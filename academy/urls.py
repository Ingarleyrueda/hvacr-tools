from django.urls import path

app_name = "academy"

from . import views

urlpatterns = [
    path("", views.mundo_list, name="list"),
    path("<slug:slug>/", views.mundo_detail, name="detail"),
    path("<slug:slug>/leccion/<int:lesson_id>/", views.lesson_detail, name="lesson"),
]
