from django.urls import path

from . import sandbox_views, square_webhook, views

urlpatterns = [
    path("membresias/", views.memberships, name="memberships"),
    path("solicitudes/", views.membership_requests, name="membership_requests"),
    path("square/sandbox/", sandbox_views.sandbox, name="square_sandbox"),
    path("square/webhook/", square_webhook.square_webhook, name="square_webhook"),
]
