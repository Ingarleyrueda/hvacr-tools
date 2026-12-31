"""Commercial checkout staging. Off by default; no direct charging or card data."""
import os
import re
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import square_pilot
from .access import PRO_PLAN_CODE, PRO_MONTHLY_AI_LIMIT, PRO_DAILY_AI_LIMIT, has_pro_access
from .models import Plan, SquarePilotCheckout, Subscription


def capacity():
    from core.assistant import ai_available, commercial_ai_limits
    if os.getenv("SQUARE_PRO_PUBLIC_ENABLED") != "1" or not square_pilot.configured():
        return 0
    limits = commercial_ai_limits()
    if (not ai_available() or not limits
            or not os.getenv("SQUARE_WEBHOOK_SIGNATURE_KEY", "").strip()
            or os.getenv("SQUARE_WEBHOOK_NOTIFICATION_URL") != "https://ignicionhvacr.com/billing/square/webhook/"):
        return 0
    from accounts import legal, recovery
    from . import square_cancel
    if (os.getenv("SQUARE_PRO_PUBLIC_TERMS_VERSION") != legal.LEGAL_VERSION
            or not legal.approved() or not recovery.ready() or not square_cancel.enabled()):
        return 0
    try:
        cap = int(os.getenv("SQUARE_PRO_PUBLIC_CHECKOUT_CAP", "0"))
    except ValueError:
        return 0
    month, day = limits
    return cap if 1 <= cap <= min(50, month // PRO_MONTHLY_AI_LIMIT, day // PRO_DAILY_AI_LIMIT) else 0


def eligible(user):
    return bool(user.is_authenticated and user.is_active and not user.is_staff and not user.is_superuser
                and not square_pilot.student_allowed(user))


def pending(user):
    return SquarePilotCheckout.objects.filter(user=user, commercial_consent_at__isnull=False)


def existing_user(user):
    return bool(user.is_authenticated and user.is_active and not user.is_staff and not user.is_superuser
                and pending(user).exists())


def can_buy(user):
    cap = capacity()
    if not cap or not eligible(user) or has_pro_access(user):
        return False
    if Subscription.objects.filter(user=user, provider="square", plan__code=PRO_PLAN_CODE).exists():
        return False
    if pending(user).exists():
        return True
    return (not SquarePilotCheckout.objects.filter(user=user).exists()
        and SquarePilotCheckout.objects.filter(commercial_consent_at__isnull=False).count() < cap)


@transaction.atomic
def reserve_attempt(user, location, variation):
    # Lock the single plan row before counting/reserving. The lifetime cap
    # includes abandoned attempts: an operator must review before raising it.
    plan = square_pilot.exact_local_plan()
    Plan.objects.select_for_update().get(pk=plan.pk)
    if not can_buy(user):
        raise square_pilot.PilotError("La compra no está disponible para tu cuenta.")
    previous = pending(user).first()
    if previous:
        return previous
    if SquarePilotCheckout.objects.filter(commercial_consent_at__isnull=False).count() >= capacity():
        raise square_pilot.PilotError("No hay cupos disponibles para nuevas membresías.")
    return SquarePilotCheckout.objects.create(user=user, location_id=location, variation_id=variation,
        commercial_consent_at=timezone.now(), commercial_terms_version=os.environ["SQUARE_PRO_PUBLIC_TERMS_VERSION"])


def note(attempt):
    return "ignicion-pro:" + attempt.attempt_key.hex


@transaction.atomic
def reserve_check(user):
    attempt = pending(user).select_for_update().first()
    if not attempt or not attempt.order_id:
        raise square_pilot.PilotError("No existe una orden para consultar.")
    now = timezone.now()
    if attempt.last_checked_at and now - attempt.last_checked_at < timedelta(seconds=3):
        raise square_pilot.PilotError("Espera unos segundos antes de consultar nuevamente.")
    attempt.last_checked_at = now
    attempt.save(update_fields=["last_checked_at"])


def link_paid_invoice(object_id):
    """A signed event supplies a lookup hint only; verify all Square records again.

    Route by exact local order ID or an opaque payment note; never scan accounts or
    associate by email. A missing note falls back to the authenticated return flow.
    """
    if not square_pilot.configured():
        return None
    attempts = SquarePilotCheckout.objects.filter(commercial_consent_at__isnull=False,
        subscription__isnull=True, order_id__isnull=False)
    if not attempts.exists():
        return None
    invoice = square_pilot.record("invoices", square_pilot.required_identifier(object_id), "invoice")
    if invoice.get("location_id") != square_pilot.settings_ids()[0] or not invoice.get("subscription_id"):
        return None
    order_id = square_pilot.required_identifier(invoice.get("order_id"))
    attempt = attempts.filter(order_id=order_id).first()
    if not attempt:
        billed = square_pilot.record("orders", order_id, "order")
        tenders = billed.get("tenders") or []
        if len(tenders) != 1 or not isinstance(tenders[0], dict) or not tenders[0].get("payment_id"):
            return None
        payment = square_pilot.record("payments", square_pilot.required_identifier(tenders[0]["payment_id"]), "payment")
        hint = payment.get("note", "")
        if not isinstance(hint, str) or not re.fullmatch(r"ignicion-pro:[0-9a-f]{32}", hint):
            return None
        attempt = attempts.filter(attempt_key=hint.split(":")[1]).first()
    if not attempt or not existing_user(attempt.user):
        return None
    return square_pilot.verify(attempt.user, expected_subscription_id=square_pilot.required_identifier(invoice["subscription_id"]),
                               expected_invoice_id=square_pilot.required_identifier(invoice["id"]), commercial=True)
