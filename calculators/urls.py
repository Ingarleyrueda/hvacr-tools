from django.urls import path

app_name = "calculators"

from . import views

urlpatterns = [
    path("", views.calculator_list, name="list"),
    path("<slug:slug>/", views.calculator_run, name="run"),
]
