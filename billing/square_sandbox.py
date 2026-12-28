"""Private integration test against Square's isolated Sandbox only."""
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ORIGIN = "https://connect.squareupsandbox.com"
AMOUNT = 2900
KEYS = ("SQUARE_SANDBOX_APPLICATION_ID", "SQUARE_SANDBOX_ACCESS_TOKEN", "SQUARE_SANDBOX_LOCATION_ID")


class SandboxError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def configured():
    return all(os.getenv(key, "").strip() for key in KEYS)


def api(method, path, payload=None):
    if not configured():
        raise SandboxError("Faltan credenciales de prueba en Render.")
    if not path.startswith("/v2/"):
        raise SandboxError("Ruta Sandbox no válida.")
    req = Request(ORIGIN + path, method=method,
                  data=json.dumps(payload).encode() if payload is not None else None,
                  headers={"Authorization": "Bearer " + os.environ["SQUARE_SANDBOX_ACCESS_TOKEN"].strip(),
                           "Square-Version": "2026-12-16", "Content-Type": "application/json"})
    try:
        with build_opener(NoRedirect()).open(req, timeout=12) as response:
            result = json.loads(response.read(1_000_000))
    except HTTPError as exc:
        raise SandboxError(f"Square Sandbox respondió HTTP {exc.code}.") from None
    except (URLError, TimeoutError, OSError, ValueError):
        raise SandboxError("No se pudo conectar con Square Sandbox.") from None
    if not isinstance(result, dict) or result.get("errors"):
        raise SandboxError("Square no confirmó la operación Sandbox.")
    return result


def location():
    expected = os.environ["SQUARE_SANDBOX_LOCATION_ID"].strip()
    items = api("GET", "/v2/locations").get("locations")
    if isinstance(items, list):
        for x in items:
            if isinstance(x, dict) and x.get("id") == expected and x.get("status") == "ACTIVE" and x.get("currency") == "USD":
                return {"id": expected, "name": x.get("name", "Ubicación de prueba")}
    raise SandboxError("La ubicación configurada no es una ubicación Sandbox activa en USD.")


def required_id(result, key):
    obj = result.get(key)
    value = obj.get("id") if isinstance(obj, dict) else None
    if not isinstance(value, str) or not value:
        raise SandboxError("Square no devolvió el identificador esperado.")
    return value


def test_plan_variation():
    plan = api("POST", "/v2/catalog/batch-upsert", {
        "idempotency_key": "ignicion-pro-sandbox-plan-v1",
        "batches": [{"objects": [
            {"id": "#sandbox-plan", "type": "SUBSCRIPTION_PLAN",
             "subscription_plan_data": {"name": "Ignición HVAC/R PRO Sandbox"}},
            {"id": "#sandbox-monthly", "type": "SUBSCRIPTION_PLAN_VARIATION",
             "subscription_plan_variation_data": {"name": "Ignición PRO Sandbox Mensual",
                "subscription_plan_id": "#sandbox-plan",
                "phases": [{"cadence": "MONTHLY", "ordinal": 0,
                            "pricing": {"type": "STATIC", "price": {"amount": AMOUNT, "currency": "USD"}}}]}},
        ]}],
    })
    variation = next((x.get("object_id") for x in plan.get("id_mappings", [])
                      if x.get("client_object_id") == "#sandbox-monthly"), None)
    if not isinstance(variation, str) or not variation:
        raise SandboxError("Square no confirmó el plan mensual de prueba.")
    obj = api("GET", "/v2/catalog/object/" + quote(variation, safe="")).get("object", {})
    phases = obj.get("subscription_plan_variation_data", {}).get("phases", [])
    pricing = phases[0].get("pricing", {}) if len(phases) == 1 else {}
    if (len(phases) != 1 or phases[0].get("cadence") != "MONTHLY" or phases[0].get("periods")
            or pricing.get("type") != "STATIC" or pricing.get("price") != {"amount": AMOUNT, "currency": "USD"}):
        raise SandboxError("El precio o periodicidad del plan Sandbox no coincide.")
    return variation


def validate_run(loc, run_key):
    if loc != os.environ["SQUARE_SANDBOX_LOCATION_ID"].strip() or not re.fullmatch(r"[0-9a-f]{32}", run_key):
        raise SandboxError("Identificador de prueba no válido.")


def create_test_subscription(loc, run_key):
    validate_run(loc, run_key)
    variation = test_plan_variation()
    customer = required_id(api("POST", "/v2/customers", {
        "idempotency_key": "cust-" + run_key, "given_name": "Ignicion Sandbox", "family_name": "Test",
        "email_address": "ignicion-sandbox-" + run_key[:12] + "@example.com",
        "reference_id": "ignicion-sandbox-" + run_key,
    }), "customer")
    card = required_id(api("POST", "/v2/cards", {
        "idempotency_key": "card-" + run_key, "source_id": "cnon:card-nonce-ok", "card": {"customer_id": customer},
    }), "card")
    return required_id(api("POST", "/v2/subscriptions", {
        "idempotency_key": "sub-" + run_key, "location_id": loc,
        "plan_variation_id": variation, "customer_id": customer, "card_id": card,
    }), "subscription")


def inspect_subscription(subscription_id):
    sub = api("GET", "/v2/subscriptions/" + quote(subscription_id, safe="")).get("subscription", {})
    if sub.get("id") != subscription_id:
        raise SandboxError("Square no confirmó la suscripción de prueba.")
    invoices = sub.get("invoice_ids") or []
    invoice_state, paid = "Aún no generada", False
    if invoices:
        inv = api("GET", "/v2/invoices/" + quote(invoices[0], safe="")).get("invoice", {})
        if inv.get("subscription_id") != subscription_id:
            raise SandboxError("La factura no pertenece a la suscripción de prueba.")
        invoice_state = inv.get("status", "Desconocido")
        amounts = [x.get("total_completed_amount_money", {}) for x in inv.get("payment_requests") or []]
        paid = bool(invoice_state == "PAID" and amounts
                    and all(x.get("currency") == "USD" and type(x.get("amount")) is int for x in amounts)
                    and sum(x["amount"] for x in amounts) == AMOUNT)
    state = sub.get("status", "Desconocido")
    codes = []
    diagnostic_unavailable = False
    if state == "DEACTIVATED":
        try:
            events = api("GET", "/v2/subscriptions/" + quote(subscription_id, safe="") + "/events")
            for event in events.get("subscription_events", []):
                if event.get("subscription_event_type") != "DEACTIVATE_SUBSCRIPTION":
                    continue
                code = (event.get("info") or {}).get("code", "")
                # Do not expose Square's raw detail: it can contain customer identifiers.
                if isinstance(code, str) and re.fullmatch(r"[A-Z0-9_]{1,100}", code):
                    codes.append(code)
        except SandboxError:
            diagnostic_unavailable = True
    return {"subscription_state": state, "invoice_state": invoice_state,
            "fully_paid": paid, "invoiced_through": sub.get("charged_through_date", ""),
            "deactivation_codes": list(dict.fromkeys(codes)),
            "diagnostic_unavailable": diagnostic_unavailable}


def sandbox_checkout_url(url):
    if not isinstance(url, str):
        return False
    try:
        parsed = urlsplit(url)
        return (parsed.scheme == "https" and parsed.netloc == "sandbox.square.link"
                and re.fullmatch(r"/u/[A-Za-z0-9_-]+/?", parsed.path) is not None
                and not parsed.query and not parsed.fragment)
    except ValueError:
        return False


def create_test_checkout(loc, run_key):
    """Create only a Square-hosted Sandbox link for the verified monthly plan."""
    validate_run(loc, run_key)
    variation = test_plan_variation()
    result = api("POST", "/v2/online-checkout/payment-links", {
        "idempotency_key": "checkout-" + run_key,
        "quick_pay": {"name": "Ignición PRO · Sandbox mensual",
                      "price_money": {"amount": AMOUNT, "currency": "USD"},
                      "location_id": loc},
        "checkout_options": {"subscription_plan_id": variation, "allow_tipping": False,
                             "redirect_url": "https://ignicionhvacr.com/billing/square/sandbox/"},
    })
    link = result.get("payment_link")
    if not isinstance(link, dict) or not sandbox_checkout_url(link.get("url")):
        raise SandboxError("Square no devolvió una URL de checkout Sandbox reconocida.")
    if not isinstance(link.get("order_id"), str) or not link["order_id"]:
        raise SandboxError("Square no confirmó la orden del checkout de prueba.")
    return {"url": link["url"], "order_id": link["order_id"],
            "link_id": required_id(result, "payment_link"), "variation": variation}


def inspect_checkout(order_id, loc):
    """Verify payment from Square, never from redirect parameters or browser input."""
    if loc != os.environ["SQUARE_SANDBOX_LOCATION_ID"].strip():
        raise SandboxError("La ubicación de prueba ya no coincide.")
    order = api("GET", "/v2/orders/" + quote(order_id, safe="")).get("order", {})
    if order.get("id") != order_id or order.get("location_id") != loc:
        raise SandboxError("Square no confirmó la orden de prueba.")
    result = {"state": order.get("state", "Desconocido"), "fully_paid": False}
    if order.get("total_money") != {"amount": AMOUNT, "currency": "USD"}:
        return result
    tenders = order.get("tenders") or []
    # The checkout is for one exact payment; do not count partial or duplicate tenders.
    if len(tenders) != 1 or not isinstance(tenders[0], dict):
        return result
    payment_id = tenders[0].get("payment_id")
    if not isinstance(payment_id, str) or not payment_id:
        return result
    payment = api("GET", "/v2/payments/" + quote(payment_id, safe="")).get("payment", {})
    refunded = payment.get("refunded_money", {"amount": 0, "currency": "USD"})
    result["fully_paid"] = bool(payment.get("id") == payment_id and payment.get("order_id") == order_id
        and payment.get("location_id") == loc and payment.get("status") == "COMPLETED"
        and payment.get("amount_money") == {"amount": AMOUNT, "currency": "USD"}
        and payment.get("total_money") == {"amount": AMOUNT, "currency": "USD"}
        and refunded == {"amount": 0, "currency": "USD"})
    return result
