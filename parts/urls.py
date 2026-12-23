from django.urls import path

app_name = "parts"

from . import views

urlpatterns = [
    path("", views.search, name="search"),
]
