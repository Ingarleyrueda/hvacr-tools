"""Authenticate events; reconcile existing subscriptions or the authorized pending student checkout."""
import base64
import hashlib
import hmac
import json
import os

from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import PaymentEvent
from . import square_reconcile, square_pilot, public_checkout


def verify_signature(secret, notification_url, body, signature):
    if not secret or not notification_url or not signature:
        return False
    if not isinstance(body, bytes):
        return False
    payload = notification_url.encode("utf-8") + body
    expected = base64.b64encode(hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).digest()).decode("utf-8")
    return hmac.compare_digest(expected.encode("ascii"), signature.encode("utf-8"))


@csrf_exempt
@require_POST
def square_webhook(request):
    # Use the exact Square-registered URL; do not trust a proxy or request Host header.
    secret = os.getenv("SQUARE_WEBHOOK_SIGNATURE_KEY", "")
    url = os.getenv("SQUARE_WEBHOOK_NOTIFICATION_URL", "")
    merchant = os.getenv("SQUARE_MERCHANT_ID", "")
    signature = request.headers.get("x-square-hmacsha256-signature", "")
    body = request.body
    if not merchant or not verify_signature(secret, url, body, signature):
        return HttpResponse(status=403)
    if len(body) > 256000:
        return HttpResponse(status=413)
    try:
        event = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return HttpResponse(status=400)
    if not isinstance(event, dict) or event.get("merchant_id") != merchant:
        return HttpResponse(status=403)
    event_id = event.get("event_id")
    event_type = event.get("type", "")
    if not isinstance(event_id, str) or not event_id or len(event_id) > 120 or not isinstance(event_type, str) or len(event_type) > 120:
        return HttpResponse(status=400)

    # Keep only important routing metadata, not customer/payment details.
    data = event.get("data")
    object_id = data.get("id", "") if isinstance(data, dict) else ""
    try:
        with transaction.atomic():
            receipt, created = PaymentEvent.objects.get_or_create(
                provider="square",
                event_id=event_id,
                defaults={
                    "event_type": event_type,
                    "payload": {"merchant_id": merchant, "object_id": object_id if isinstance(object_id, str) else ""},
                },
            )
            changed = False
            if created:
                linked, changed = square_reconcile.reconcile_event(event_type, object_id)
                if not linked and event_type == "invoice.payment_made":
                    linked = square_pilot.link_paid_invoice(object_id)
                    if not linked:
                        linked = public_checkout.link_paid_invoice(object_id)
                    changed = bool(linked)
                if linked:
                    receipt.subscription = linked
                    receipt.save(update_fields=["subscription"])
    except (square_reconcile.ReconcileError, square_pilot.PilotError):
        # Roll back the receipt so Square can retry. Never grant access after a failed lookup.
        return HttpResponse(status=503)
    return JsonResponse({"status": "received", "access_changed": changed})
