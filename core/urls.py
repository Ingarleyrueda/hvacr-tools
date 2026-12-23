from django.urls import path

from . import views, assistant_views

urlpatterns = [
    path("", views.home, name="home"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("empresa/termometro/", views.assessment, name="assessment"),
    path("empresa/cotiza/", views.quote, name="quote"),
    path("empresa/indicadores/", views.metrics, name="metrics"),
    path("empresa/plan/", views.mentorship_plan, name="mentorship_plan"),
    path("empresa/plan/compromisos/", views.add_commitment, name="add_commitment"),
    path("empresa/plan/compromisos/<int:task_id>/", views.update_commitment, name="update_commitment"),
    path("asistentes/", assistant_views.assistant_home, name="assistant_home"),
    path("asistentes/historial/<int:run_id>/", assistant_views.assistant_result, name="assistant_result"),
    path("asistentes/historial/<int:run_id>/eliminar/", assistant_views.assistant_delete, name="assistant_delete"),
    path("asistentes/<slug:tool>/", assistant_views.assistant_tool, name="assistant_tool"),
    path("mentor/", views.mentor_dashboard, name="mentor_dashboard"),
    path("mentor/estudiantes/<int:student_id>/", views.mentor_student, name="mentor_student"),
]
