from django.urls import path

from . import square_webhook

urlpatterns = [
    path("square/webhook/", square_webhook.square_webhook, name="square_webhook"),
]
