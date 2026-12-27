from django.urls import path

app_name = "diagnosis"

from . import views, guide_views

urlpatterns = [
    path("", views.new_session, name="new"),
    path("guias/", guide_views.guide_list, name="guide_list"),
    path("guias/<slug:slug>/", guide_views.guide_run, name="guide_run"),
    path("guias/<slug:slug>/<int:pk>/", guide_views.guide_run, name="guide_edit"),
    path("guias/<slug:slug>/<int:pk>/eliminar/", guide_views.guide_delete, name="guide_delete"),
]

