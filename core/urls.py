from django.urls import path

from . import views, assistant_views, community_views, funnel_views, worksheet_views

urlpatterns = [
    path("", views.home, name="home"),
    path("empieza/", funnel_views.start, name="funnel_start"),
    path("empieza/perfil/", funnel_views.profile, name="lead_profile"),
    path("empieza/herramientas/", funnel_views.tools, name="funnel_tools"),
    path("mentor/prospectos/", funnel_views.prospects, name="mentor_prospects"),
    path("mentor/prospectos/<int:pk>/estado/", funnel_views.change_stage, name="prospect_stage"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("empresa/mundos/", worksheet_views.worksheet_list, name="business_worksheets"),
    path("empresa/mundos/<slug:slug>/", worksheet_views.worksheet, name="business_worksheet"),
    path("empresa/mundos/<slug:slug>/eliminar/", worksheet_views.worksheet_delete, name="business_worksheet_delete"),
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
    path("comunidad/", community_views.community_home, name="community_home"),
    path("comunidad/publicacion/<int:post_id>/", community_views.community_detail, name="community_detail"),
    path("comunidad/publicacion/<int:post_id>/reaccion/", community_views.community_react, name="community_react"),
    path("comunidad/publicacion/<int:post_id>/reportar/", community_views.community_report, name="community_report"),
    path("comunidad/publicacion/<int:post_id>/retirar/", community_views.community_withdraw, name="community_withdraw"),
    path("comunidad/comentario/<int:comment_id>/retirar/", community_views.community_withdraw_comment, name="community_withdraw_comment"),
    path("mentor/comunidad/", community_views.community_moderation, name="community_moderation"),
    path("mentor/", views.mentor_dashboard, name="mentor_dashboard"),
    path("mentor/estudiantes/<int:student_id>/", views.mentor_student, name="mentor_student"),
]


