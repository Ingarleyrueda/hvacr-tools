import base64
import hashlib
import hmac
import json
import os

from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import PaymentEvent


def verify_signature(secret, transport_url, body, signature):
    if not secret or not signature:
        return False
    payload = (transport_url + body).encode("utf-8")
    expected = base64.b64encode(hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).digest()).decode("utf-8")
    return hmac.compare_digest(expected, signature)


@csrf_exempt
@require_POST
def square_webhook(request):
    secret = os.getenv("SQUARE_WEBHOOK_SIGNATURE_KEY", "")
    signature = request.headers.get("Square-Signature", "")
    body = request.body.decode("utf-8")

    if not verify_signature(secret, request.build_absolute_uri(request.path), body, signature):
        return HttpResponse(status=403)

    try:
        event = json.loads(body)
    except json.JSONDecodeError:
        return HttpResponse(status=400)

    event_id = event.get("event_id") or event.get("id")
    if not event_id:
        return HttpResponse(status=400)

    # TODO: map Square subscription/payment objects to Subscription and update access.
    # Store every event first; access changes only after the mapping is validated.
    PaymentEvent.objects.get_or_create(
        provider="square",
        event_id=event_id,
        defaults={
            "event_type": event.get("type", ""),
            "payload": event,
        },
    )
    return JsonResponse({"status": "accepted"})
