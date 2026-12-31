"""Read-only production reconciliation for explicitly linked Square subscriptions.

Disabled by default. No checkout, charging, or customer matching by email.
The webhook is a signal; Square's current API records are the source of truth.
"""
import json
import os
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from urllib.parse import quote
from urllib.request import Request, build_opener
from urllib.error import URLError
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.db import transaction
from django.utils import timezone

from .access import PRO_PLAN_CODE
from .models import Subscription
from .square_sandbox import NoRedirect

ORIGIN = "https://connect.squareup.com"
AMOUNT = 2900
KEYS = ("SQUARE_PRO_ACCESS_TOKEN", "SQUARE_PRO_LOCATION_ID", "SQUARE_PRO_PLAN_VARIATION_ID")
INVOICE_EVENTS = {"invoice.published", "invoice.payment_made", "invoice.updated",
                  "invoice.refunded", "invoice.canceled", "invoice.scheduled_charge_failed"}
SUB_EVENTS = {"subscription.created", "subscription.updated"}


class ReconcileError(Exception):
    pass


def enabled():
    return os.getenv("SQUARE_PRO_SYNC_ENABLED") == "1"


def api_get(path):
    if not enabled() or not all(os.getenv(k, "").strip() for k in KEYS):
        raise ReconcileError("Square production reconciliation is not configured")
    if not path.startswith(("/v2/subscriptions/", "/v2/invoices/")):
        raise ReconcileError("Invalid read path")
    request = Request(ORIGIN + path, method="GET", headers={
        "Authorization": "Bearer " + os.environ["SQUARE_PRO_ACCESS_TOKEN"].strip(),
        "Square-Version": "2026-12-16",
        "Accept": "application/json",
    })
    try:
        with build_opener(NoRedirect()).open(request, timeout=5) as response:
            result = json.loads(response.read(1_000_000))
    except (URLError, OSError, ValueError):
        raise ReconcileError("Square production lookup failed") from None
    if not isinstance(result, dict) or result.get("errors"):
        raise ReconcileError("Square production lookup failed")
    return result


def get_record(kind, record_id):
    path = "/v2/" + {"subscription": "subscriptions", "invoice": "invoices"}[kind]
    result = api_get(path + "/" + quote(record_id, safe="")).get(kind)
    if not isinstance(result, dict) or result.get("id") != record_id:
        raise ReconcileError("Square record not verified")
    return result


def exact_paid(invoice):
    requests = invoice.get("payment_requests")
    if invoice.get("status") != "PAID" or not isinstance(requests, list) or not requests:
        return False
    for key in ("computed_amount_money", "total_completed_amount_money"):
        amounts = []
        for request in requests:
            if not isinstance(request, dict):
                return False
            money = request.get(key)
            if not isinstance(money, dict) or money.get("currency") != "USD" or type(money.get("amount")) is not int or money["amount"] < 0:
                return False
            amounts.append(money["amount"])
        if sum(amounts) != AMOUNT:
            return False
    return True


def verified_period(sub):
    """charged_through_date is inclusive billing coverage, NOT proof of payment."""
    try:
        zone = ZoneInfo(sub["timezone"])
        start = date.fromisoformat(sub["start_date"])
        billed_through = date.fromisoformat(sub["charged_through_date"])
        end = billed_through + timedelta(days=1)
        if sub.get("canceled_date"):
            end = min(end, date.fromisoformat(sub["canceled_date"]))
        if end <= start:
            return None
        return (datetime.combine(start, time.min, zone), datetime.combine(end, time.min, zone))
    except (KeyError, TypeError, ValueError, OverflowError, ZoneInfoNotFoundError):
        return None


def set_state(link, status, period=None):
    before = (link.status, link.current_period_start, link.current_period_end)
    link.status = status
    link.current_period_start, link.current_period_end = period or (None, None)
    after = (link.status, link.current_period_start, link.current_period_end)
    if before != after:
        link.save(update_fields=["status", "current_period_start", "current_period_end", "updated_at"])
    return before != after


@transaction.atomic
def reconcile_event(event_type, object_id):
    """Never create local links or grant access to a user based on webhook data."""
    if not enabled() or event_type not in INVOICE_EVENTS | SUB_EVENTS:
        return None, False
    if not isinstance(object_id, str) or not object_id or len(object_id) > 120:
        raise ReconcileError("Invalid Square event object")
    if event_type in INVOICE_EVENTS:
        invoice = get_record("invoice", object_id)
        subscription_id = invoice.get("subscription_id")
    else:
        subscription_id = object_id
    if not isinstance(subscription_id, str) or not subscription_id:
        return None, False
    link = Subscription.objects.select_for_update().filter(
        provider="square", provider_subscription_id=subscription_id,
        plan__code=PRO_PLAN_CODE, plan__price_usd=Decimal("29.00"), plan__active=True,
    ).first()
    if not link or not link.provider_customer_id:
        return None, False
    sub = get_record("subscription", subscription_id)
    if (sub.get("customer_id") != link.provider_customer_id
            or sub.get("location_id") != os.getenv("SQUARE_PRO_LOCATION_ID", "").strip()
            or sub.get("plan_variation_id") != os.getenv("SQUARE_PRO_PLAN_VARIATION_ID", "").strip()):
        return link, set_state(link, Subscription.Status.PAST_DUE)
    try:
        cancellation = date.fromisoformat(sub["canceled_date"]) if sub.get("canceled_date") else None
    except (ValueError, TypeError):
        raise ReconcileError("Invalid cancellation date") from None
    cancellation_changed = cancellation != link.cancel_effective_on
    if cancellation_changed:
        link.cancel_effective_on = cancellation
        link.save(update_fields=["cancel_effective_on", "updated_at"])
    if sub.get("status") != "ACTIVE":
        changed = set_state(link, Subscription.Status.CANCELED if sub.get("status") in
                            {"CANCELED", "DEACTIVATED", "COMPLETED"} else Subscription.Status.PAST_DUE)
        return link, changed or cancellation_changed
    ids = sub.get("invoice_ids")
    period = verified_period(sub)
    if not isinstance(ids, list) or not ids or not isinstance(ids[0], str) or not period:
        return link, set_state(link, Subscription.Status.PAST_DUE) or cancellation_changed
    # Square lists the latest invoice first. An older paid invoice cannot unlock a newer unpaid period.
    latest = get_record("invoice", ids[0])
    recipient = latest.get("primary_recipient")
    if (latest.get("subscription_id") != subscription_id
            or latest.get("location_id") != sub.get("location_id")
            or not isinstance(recipient, dict) or recipient.get("customer_id") != link.provider_customer_id
            or not exact_paid(latest) or not period[0] <= timezone.now() < period[1]):
        return link, set_state(link, Subscription.Status.PAST_DUE) or cancellation_changed
    return link, set_state(link, Subscription.Status.ACTIVE, period) or cancellation_changed
