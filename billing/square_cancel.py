"""Cancel only a user's verified subscription, with persistent ambiguous-write protection."""
import os
from datetime import date, timedelta
from decimal import Decimal
from urllib.parse import quote

from django.db import transaction
from django.utils import timezone

from . import square_pilot, square_reconcile
from .access import PRO_PLAN_CODE
from .models import SquarePilotCheckout, Subscription


def enabled():
    return os.getenv("SQUARE_PRO_SELF_CANCEL_ENABLED") == "1" and square_pilot.configured()


def owned(user):
    if not user.is_authenticated or not user.is_active:
        return Subscription.objects.none()
    return Subscription.objects.filter(user=user, provider="square", plan__code=PRO_PLAN_CODE,
        plan__price_usd=Decimal("29.00"), plan__interval="monthly",
        squarepilotcheckout__user=user, squarepilotcheckout__verified_at__isnull=False
    ).exclude(provider_subscription_id="").exclude(provider_customer_id="")


def get_remote(link):
    remote = square_pilot.record("subscriptions", link.provider_subscription_id, "subscription")
    check_remote(link, remote)
    return remote


def check_remote(link, remote):
    loc, variation = square_pilot.settings_ids()
    if (not isinstance(remote, dict) or remote.get("id") != link.provider_subscription_id
        or remote.get("customer_id") != link.provider_customer_id
        or remote.get("location_id") != loc or remote.get("plan_variation_id") != variation):
        raise square_pilot.PilotError("No se confirmó la identidad de tu suscripción en Square. Contacta soporte.")


def cancellation_date(remote):
    raw = remote.get("canceled_date")
    try:
        return date.fromisoformat(raw) if raw else None
    except (TypeError, ValueError):
        raise square_pilot.PilotError("Square devolvió una fecha de cancelación no válida.")


def apply_state(link, remote):
    check_remote(link, remote)
    effective = cancellation_date(remote)
    changed = []
    if effective and link.cancel_effective_on != effective:
        link.cancel_effective_on = effective
        changed.append("cancel_effective_on")
    if remote.get("status") == "CANCELED":
        link.status = Subscription.Status.CANCELED
        link.current_period_end = None
        link.current_period_start = None
        changed.extend(["status","current_period_end","current_period_start"])
    elif effective and remote.get("status") == "ACTIVE":
        # Never extend local access on the basis of cancellation data.
        period = square_reconcile.verified_period(remote)
        if period and link.current_period_end and period[1] < link.current_period_end:
            link.current_period_end = period[1]
            changed.append("current_period_end")
    if changed:
        link.save(update_fields=[*changed,"updated_at"])
    return bool(effective or remote.get("status") == "CANCELED")


@transaction.atomic
def reserve(user):
    link = owned(user).select_for_update().first()
    if not link or not enabled():
        raise square_pilot.PilotError("La cancelación automática no está disponible; contacta soporte.")
    if link.cancel_requested_at or link.cancel_effective_on or link.status == Subscription.Status.CANCELED:
        return link.pk, False
    remote = get_remote(link)
    if apply_state(link, remote):
        return link.pk, False
    if remote.get("status") != "ACTIVE":
        raise square_pilot.PilotError("Contacta soporte para gestionar esta suscripción.")
    # Commit the marker before the external POST. A timeout cannot silently
    # trigger another cancellation action on a repeated submission.
    link.cancel_requested_at = timezone.now()
    link.save(update_fields=["cancel_requested_at","updated_at"])
    return link.pk, True


def cancel(user):
    pk, should_write = reserve(user)
    link = owned(user).get(pk=pk)
    if not should_write:
        return link
    try:
        result = square_pilot.api("POST", "/v2/subscriptions/" + quote(link.provider_subscription_id,safe="") + "/cancel")
        remote = result.get("subscription")
        with transaction.atomic():
            locked = owned(user).select_for_update().get(pk=pk)
            apply_state(locked, remote)
            return locked
    except square_pilot.PilotError:
        # Pending is durable. User can verify current state, or contact support;
        # never say canceled when Square has not confirmed it.
        raise square_pilot.PilotError("Solicitud registrada, pero Square aún no confirmó la cancelación. Consulta el estado o contacta soporte.") from None


@transaction.atomic
def reserve_refresh(user):
    link = owned(user).first()
    if not link or not square_pilot.configured():
        raise square_pilot.PilotError("No se puede consultar esta suscripción; contacta soporte.")
    attempt = SquarePilotCheckout.objects.select_for_update().get(subscription=link, user=user)
    now = timezone.now()
    if attempt.last_checked_at and now - attempt.last_checked_at < timedelta(seconds=3):
        raise square_pilot.PilotError("Espera unos segundos antes de consultar nuevamente.")
    attempt.last_checked_at = now
    attempt.save(update_fields=["last_checked_at"])
    return link.pk


def refresh(user):
    pk = reserve_refresh(user)
    return refresh_reserved(user, pk)


@transaction.atomic
def refresh_reserved(user, pk):
    link = owned(user).select_for_update().filter(pk=pk).first()
    if not link or not square_pilot.configured():
        raise square_pilot.PilotError("No se puede consultar esta suscripción; contacta soporte.")
    apply_state(link, get_remote(link))
    return link
