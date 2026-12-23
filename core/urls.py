from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("empresa/termometro/", views.assessment, name="assessment"),
    path("empresa/cotiza/", views.quote, name="quote"),
    path("empresa/indicadores/", views.metrics, name="metrics"),
]
