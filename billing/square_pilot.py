"""Real Square checkout, restricted to named pilot accounts or gated commercial access.

This module only creates a hosted checkout link, never submits a payment. The
buyer must approve and submit payment at Square. No card data enters Django.
"""
import json
import os
import re
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, build_opener

from django.db import transaction
from django.utils import timezone

from . import square_reconcile
from .access import PRO_PLAN_CODE, has_pro_access
from .models import Plan, SquarePilotCheckout, Subscription
from .square_sandbox import NoRedirect

ORIGIN = "https://connect.squareup.com"
MONEY = {"amount": 2900, "currency": "USD"}


class PilotError(Exception):
    pass


def student_allowed(user):
    user_id = os.getenv("SQUARE_PRO_STUDENT_PILOT_USER_ID", "").strip()
    return bool(user_id and user.is_authenticated and user.is_active
                and not user.is_staff and not user.is_superuser and str(user.pk) == user_id)


def allowed(user):
    username = os.getenv("FDLV_AI_PILOT_USERNAME", "").strip()
    return student_allowed(user) or bool(username and user.is_authenticated and user.is_active and user.is_staff
                and user.get_username() == username)


def configured():
    return (os.getenv("SQUARE_PRO_PILOT_ENABLED") == "1" and square_reconcile.enabled()
            and all(os.getenv(k, "").strip() for k in (*square_reconcile.KEYS, "SQUARE_MERCHANT_ID")))


def api(method, path, payload=None):
    if not configured():
        raise PilotError("El piloto de producción no está configurado o está deshabilitado.")
    read = re.fullmatch(r"/v2/(locations|catalog/object|orders|payments|subscriptions|invoices)/[^/]+", path)
    cancel = re.fullmatch(r"/v2/subscriptions/[^/]+/cancel", path)
    allowed_path = ((method == "GET" and read) or
                    (method == "POST" and cancel and os.getenv("SQUARE_PRO_SELF_CANCEL_ENABLED") == "1" and payload is None) or
                    (method == "POST" and path in {"/v2/online-checkout/payment-links", "/v2/subscriptions/search"}))
    if not allowed_path:
        raise PilotError("Operación piloto no permitida.")
    req = Request(ORIGIN + path, method=method,
                  data=json.dumps(payload).encode() if payload is not None else None,
                  headers={"Authorization": "Bearer " + os.environ["SQUARE_PRO_ACCESS_TOKEN"].strip(),
                           "Square-Version": "2026-12-16", "Content-Type": "application/json"})
    try:
        with build_opener(NoRedirect()).open(req, timeout=8) as response:
            result = json.loads(response.read(1_000_000))
    except HTTPError as exc:
        raise PilotError(f"Square respondió HTTP {exc.code}; no se confirmó la operación.") from None
    except (URLError, OSError, ValueError):
        raise PilotError("No se pudo confirmar la respuesta de Square; reintenta sin crear otro enlace.") from None
    if not isinstance(result, dict) or result.get("errors"):
        raise PilotError("Square no confirmó la operación.")
    return result


def record(resource, object_id, key):
    data = api("GET", "/v2/" + resource + "/" + quote(object_id, safe="")).get(key)
    if not isinstance(data, dict) or data.get("id") != object_id:
        raise PilotError("Square no confirmó el identificador del registro.")
    return data


def settings_ids():
    return (os.getenv("SQUARE_PRO_LOCATION_ID", "").strip(), os.getenv("SQUARE_PRO_PLAN_VARIATION_ID", "").strip())


def verify_plan(loc, variation):
    location = record("locations", loc, "location")
    if (location.get("status") != "ACTIVE" or location.get("currency") != "USD"
            or location.get("merchant_id") != os.getenv("SQUARE_MERCHANT_ID", "").strip()):
        raise PilotError("No se confirmó la sucursal activa en USD del comercio indicado.")
    obj = record("catalog/object", variation, "object")
    data = obj.get("subscription_plan_variation_data") or {}
    phases = data.get("phases") or []
    if (obj.get("type") != "SUBSCRIPTION_PLAN_VARIATION" or obj.get("is_deleted")
            or len(phases) != 1 or not isinstance(phases[0], dict)):
        raise PilotError("La variación de suscripción no es la esperada.")
    phase = phases[0]
    pricing = phase.get("pricing") or {}
    if (phase.get("cadence") != "MONTHLY" or phase.get("periods") is not None
            or pricing.get("type") != "STATIC" or pricing.get("price") != MONEY):
        raise PilotError("El precio o periodicidad de la variación no coincide con $29 mensuales.")


def safe_url(url):
    if not isinstance(url, str):
        return False
    try:
        parsed = urlsplit(url)
        return (parsed.scheme == "https" and parsed.netloc == "square.link"
                and re.fullmatch(r"/u/[A-Za-z0-9_-]+/?", parsed.path) is not None
                and not parsed.query and not parsed.fragment)
    except ValueError:
        return False


def exact_local_plan():
    plan = Plan.objects.filter(code=PRO_PLAN_CODE, interval=Plan.Interval.MONTHLY,
                               price_usd=Decimal("29.00"), active=True).first()
    if not plan:
        raise PilotError("El plan local Pro de $29 mensuales no está disponible.")
    return plan


def check_attempt(attempt):
    if (attempt.location_id, attempt.variation_id) != settings_ids():
        raise PilotError("La configuración de Square cambió; no se puede reusar este intento.")


def required_identifier(value):
    if not isinstance(value, str) or not value or len(value) > 120:
        raise PilotError("Falta un identificador de Square válido.")
    return value


def start(user, commercial=False):
    from . import public_checkout
    if not (public_checkout.can_buy(user) if commercial else allowed(user)) or not configured():
        raise PilotError("Piloto no autorizado o deshabilitado.")
    loc, variation = settings_ids()
    exact_local_plan()
    if (commercial or student_allowed(user)) and has_pro_access(user):
        raise PilotError("Ya tienes acceso Pro; no crees otro cobro.")
    if Subscription.objects.filter(user=user, provider="square", plan__code=PRO_PLAN_CODE).exists():
        raise PilotError("Ya existe una suscripción vinculada; no se creará otro enlace.")
    # Persist the idempotency key before making any external write. Reuse it after
    # timeouts and protect concurrent requests; never reset an attempt automatically.
    if commercial:
        attempt = public_checkout.reserve_attempt(user, loc, variation)
    else:
        attempt, _ = SquarePilotCheckout.objects.get_or_create(user=user,
                                 defaults={"location_id": loc, "variation_id": variation})
    with transaction.atomic():
        attempt = SquarePilotCheckout.objects.select_for_update().get(pk=attempt.pk)
        check_attempt(attempt)
        if bool(attempt.commercial_consent_at) != commercial:
            raise PilotError("Este intento pertenece a otro flujo de compra.")
        if attempt.order_id:
            return attempt
        if Subscription.objects.filter(user=user, provider="square", plan__code=PRO_PLAN_CODE).exists():
            raise PilotError("Ya existe una suscripción vinculada; no se creará otro enlace.")
        verify_plan(loc, variation)
        payload = {
            "idempotency_key": "pilot-" + attempt.attempt_key.hex,
            "quick_pay": {"name": "Ignición HVAC/R Pro · Mensual",
                          "price_money": MONEY, "location_id": loc},
            "checkout_options": {"subscription_plan_id": variation, "allow_tipping": False,
                                 "redirect_url": ("https://ignicionhvacr.com/billing/square/pilot/?returned=1"
                                                  if student_allowed(user) else "https://ignicionhvacr.com/billing/square/pilot/")},
        }
        if commercial:
            payload["checkout_options"]["redirect_url"] = "https://ignicionhvacr.com/billing/square/checkout/?returned=1"
            payload["payment_note"] = public_checkout.note(attempt)
        data = api("POST", "/v2/online-checkout/payment-links", payload).get("payment_link")
        if not isinstance(data, dict) or not safe_url(data.get("url")):
            raise PilotError("Square no confirmó un enlace de pago de producción reconocido.")
        attempt.link_id = required_identifier(data.get("id"))
        attempt.order_id = required_identifier(data.get("order_id"))
        attempt.checkout_url = data["url"]
        attempt.save(update_fields=["link_id", "order_id", "checkout_url"])
        return attempt


def check_order(attempt, order):
    if order.get("location_id") != attempt.location_id or order.get("total_money") != MONEY:
        raise PilotError("Importe o sucursal de la orden no coincide.")


def paid_order(attempt, order, customer=None):
    check_order(attempt, order)
    tenders = order.get("tenders") or []
    if len(tenders) != 1 or not isinstance(tenders[0], dict) or not tenders[0].get("payment_id"):
        raise PilotError("Square aún no confirmó un pago único para esta orden. No vuelvas a pagar.")
    payment = record("payments", required_identifier(tenders[0]["payment_id"]), "payment")
    if (payment.get("order_id") != order["id"] or payment.get("location_id") != attempt.location_id
            or payment.get("status") != "COMPLETED" or payment.get("amount_money") != MONEY
            or payment.get("total_money") != MONEY
            or payment.get("refunded_money", {"amount": 0, "currency": "USD"}) != {"amount": 0, "currency": "USD"}):
        raise PilotError("El pago inicial de $29 no está confirmado. No vuelvas a pagar.")
    paid_customer = required_identifier(payment.get("customer_id"))
    if (customer and paid_customer != customer) or (order.get("customer_id") and order["customer_id"] != paid_customer):
        raise PilotError("El cliente del pago no coincide con la orden.")
    return paid_customer


def digital_fulfillment_uid(order):
    fulfillments = order.get("fulfillments") or []
    if len(fulfillments) != 1 or not isinstance(fulfillments[0], dict) or fulfillments[0].get("type") != "DIGITAL":
        raise PilotError("No se identificó el servicio digital único de la orden.")
    return required_identifier(fulfillments[0].get("uid"))


def check_subscription_order(attempt, checkout, billed, customer):
    # Square can copy the hosted checkout order into a separate invoice order.
    # A unique shared digital fulfillment ID is required, not just same price/customer.
    for order in (checkout, billed):
        check_order(attempt, order)
        if order.get("customer_id") != customer:
            raise PilotError("El cliente de la orden no coincide.")
        items = order.get("line_items") or []
        if (len(items) != 1 or not isinstance(items[0], dict)
                or items[0].get("name") != "Ignición HVAC/R Pro · Mensual"
                or items[0].get("quantity") != "1" or items[0].get("total_money") != MONEY):
            raise PilotError("El servicio de la orden no coincide.")
    if (digital_fulfillment_uid(checkout) != digital_fulfillment_uid(billed)
            or (checkout.get("source") or {}).get("name") != (billed.get("source") or {}).get("name")
            or not (checkout.get("source") or {}).get("name")):
        raise PilotError("No se confirmó la relación exacta entre las órdenes. No vuelvas a pagar.")


def matching_subscription(attempt, customer, expected_subscription_id=None):
    result = api("POST", "/v2/subscriptions/search", {"query": {"filter": {
        "customer_ids": [customer], "location_ids": [attempt.location_id]}}, "limit": 100})
    if result.get("cursor"):
        raise PilotError("Square devolvió más resultados; se requiere revisión manual.")
    matches = []
    for item in result.get("subscriptions") or []:
        if not isinstance(item, dict) or item.get("plan_variation_id") != attempt.variation_id:
            continue
        if expected_subscription_id and item.get("id") != expected_subscription_id:
            continue
        if item.get("customer_id") != customer or item.get("location_id") != attempt.location_id:
            continue
        if item.get("status") != "ACTIVE" or not item.get("card_id"):
            continue
        matches.append(item)
    if len(matches) != 1:
        raise PilotError("No se pudo identificar una única suscripción activa del cliente; revisión manual.")
    sub = record("subscriptions", required_identifier(matches[0].get("id")), "subscription")
    if (sub.get("status") != "ACTIVE" or sub.get("customer_id") != customer or not sub.get("card_id")
            or sub.get("plan_variation_id") != attempt.variation_id or sub.get("location_id") != attempt.location_id):
        raise PilotError("La suscripción no coincide con esta compra.")
    ids = sub.get("invoice_ids") or []
    if len(ids) != 1:
        raise PilotError("La primera factura no está identificada de forma única.")
    inv = record("invoices", required_identifier(ids[0]), "invoice")
    if (inv.get("subscription_id") != sub["id"]
            or inv.get("location_id") != attempt.location_id
            or (inv.get("primary_recipient") or {}).get("customer_id") != customer
            or not square_reconcile.exact_paid(inv)):
        raise PilotError("No se confirmó la relación exacta entre factura, orden y suscripción. No vuelvas a pagar.")
    required_identifier(inv.get("order_id"))
    return sub, inv


@transaction.atomic
def verify(user, expected_subscription_id=None, expected_invoice_id=None, commercial=False):
    from . import public_checkout
    if not (public_checkout.existing_user(user) if commercial else allowed(user)) or not configured():
        raise PilotError("Piloto no autorizado o deshabilitado.")
    attempt = SquarePilotCheckout.objects.select_for_update().filter(user=user).first()
    if not attempt or not attempt.order_id:
        raise PilotError("Primero crea el enlace de pago privado.")
    check_attempt(attempt)
    if bool(attempt.commercial_consent_at) != commercial:
        raise PilotError("Este intento pertenece a otro flujo de compra.")
    if attempt.subscription_id:
        linked = attempt.subscription
        if expected_subscription_id and linked.provider_subscription_id != expected_subscription_id:
            raise PilotError("La suscripción del evento no coincide.")
        try:
            reconciled, _ = square_reconcile.reconcile_event("subscription.updated", linked.provider_subscription_id)
        except square_reconcile.ReconcileError:
            raise PilotError("No fue posible actualizar la suscripción en Square.") from None
        if not reconciled:
            raise PilotError("No fue posible reconciliar la suscripción.")
        return reconciled
    checkout = record("orders", attempt.order_id, "order")
    check_order(attempt, checkout)
    customer = checkout.get("customer_id")
    if customer:
        customer = required_identifier(customer)
    else:
        customer = paid_order(attempt, checkout)
    sub, invoice = matching_subscription(attempt, customer, expected_subscription_id)
    if expected_invoice_id and invoice["id"] != expected_invoice_id:
        raise PilotError("La factura del evento no coincide.")
    if invoice["order_id"] == attempt.order_id:
        paid_order(attempt, checkout, customer)
    else:
        billed = record("orders", invoice["order_id"], "order")
        check_subscription_order(attempt, checkout, billed, customer)
        paid_order(attempt, billed, customer)
    period = square_reconcile.verified_period(sub)
    if not period or not period[0] <= timezone.now() < period[1]:
        raise PilotError("Square no confirmó el periodo pagado.")
    if Subscription.objects.filter(provider_subscription_id=sub["id"]).exists():
        raise PilotError("Esta suscripción ya está vinculada; se requiere revisión manual.")
    if Subscription.objects.filter(user=user, provider="square", plan__code=PRO_PLAN_CODE).exists():
        raise PilotError("Ya existe una suscripción local; se requiere revisión manual.")
    link = Subscription.objects.create(user=user, plan=exact_local_plan(), provider="square",
              provider_customer_id=customer, provider_subscription_id=sub["id"],
              status=Subscription.Status.ACTIVE, current_period_start=period[0], current_period_end=period[1])
    attempt.subscription = link
    attempt.verified_at = timezone.now()
    attempt.save(update_fields=["subscription", "verified_at"])
    return link


def link_paid_invoice(object_id):
    """Only a configured student's existing checkout can be bound by an event.

    The caller must authenticate the Square event. Its ID is just a lookup hint;
    the same trusted API, order/fulfillment and payment checks used by verify()
    still apply. No user or subscription is selected by an event's email.
    """
    user_id = os.getenv("SQUARE_PRO_STUDENT_PILOT_USER_ID", "").strip()
    if not configured() or not user_id.isdecimal() or len(user_id) > 10:
        return None
    attempt = (SquarePilotCheckout.objects.select_for_update().select_related("user")
               .filter(user_id=int(user_id), subscription__isnull=True, order_id__isnull=False).first())
    if not attempt or not attempt.order_id or not student_allowed(attempt.user):
        return None
    check_attempt(attempt)
    invoice = record("invoices", required_identifier(object_id), "invoice")
    if invoice.get("location_id") != attempt.location_id or not invoice.get("subscription_id"):
        return None
    order_id = required_identifier(invoice.get("order_id"))
    checkout = record("orders", attempt.order_id, "order")
    # Before invoking full verification, establish that this event concerns the
    # durable checkout. Unrelated invoices must not grant access or cause retries.
    if order_id != attempt.order_id:
        billed = record("orders", order_id, "order")
        try:
            if digital_fulfillment_uid(checkout) != digital_fulfillment_uid(billed):
                return None
        except PilotError:
            return None
    return verify(attempt.user, expected_subscription_id=required_identifier(invoice["subscription_id"]),
                  expected_invoice_id=required_identifier(invoice["id"]))
