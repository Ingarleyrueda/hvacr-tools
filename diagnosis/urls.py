from django.urls import path

app_name = "diagnosis"

from . import views

urlpatterns = [
    path("", views.new_session, name="new"),
]
