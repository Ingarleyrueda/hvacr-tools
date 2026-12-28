from django.urls import path

from . import pilot_views, sandbox_views, square_webhook, views

urlpatterns = [
    path("membresias/", views.memberships, name="memberships"),
    path("solicitudes/", views.membership_requests, name="membership_requests"),
    path("square/pilot/", pilot_views.pilot, name="square_pilot"),
    path("square/sandbox/", sandbox_views.sandbox, name="square_sandbox"),
    path("square/webhook/", square_webhook.square_webhook, name="square_webhook"),
]
