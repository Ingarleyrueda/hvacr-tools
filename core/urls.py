from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("empresa/termometro/", views.assessment, name="assessment"),
    path("empresa/cotiza/", views.quote, name="quote"),
    path("empresa/indicadores/", views.metrics, name="metrics"),
    path("empresa/plan/", views.mentorship_plan, name="mentorship_plan"),
    path("empresa/plan/compromisos/", views.add_commitment, name="add_commitment"),
    path("empresa/plan/compromisos/<int:task_id>/", views.update_commitment, name="update_commitment"),
    path("mentor/", views.mentor_dashboard, name="mentor_dashboard"),
    path("mentor/estudiantes/<int:student_id>/", views.mentor_student, name="mentor_student"),
]
