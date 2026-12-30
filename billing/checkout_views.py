"""Commercial subscription UI, isolated from the original private pilot."""
import os

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from . import public_checkout, square_pilot
from .access import active_subscription
from .pilot_views import AUTO_DELAYS, retry_index


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def checkout(request):
    user = request.user
    existing = public_checkout.existing_user(user)
    can_buy = public_checkout.can_buy(user)
    if not (existing or can_buy):
        raise PermissionDenied
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "start" and can_buy and request.POST.get("confirm") == "on":
                if request.POST.get("terms_version") != os.getenv("SQUARE_PRO_PUBLIC_TERMS_VERSION"):
                    raise square_pilot.PilotError("La información de compra cambió. Revísala antes de continuar.")
                square_pilot.start(user, commercial=True)
                messages.success(request, "Enlace de Square preparado. Aún no se ha cobrado nada.")
            elif action == "verify" and existing:
                public_checkout.reserve_check(user)
                square_pilot.verify(user, commercial=True)
            else:
                raise square_pilot.PilotError("Confirma las condiciones antes de continuar.")
        except square_pilot.PilotError as exc:
            retry = retry_index(request.POST.get("auto_retry"))
            if action == "verify" and retry is not None:
                if retry + 1 < len(AUTO_DELAYS):
                    return redirect(reverse("square_checkout") + f"?returned=1&retry={retry+1}")
                messages.warning(request, "Square continúa verificando tu pago. No vuelvas a pagar.")
                return redirect(reverse("square_checkout") + "?pending=1")
            messages.error(request, str(exc))
        return redirect("square_checkout")
    attempt = public_checkout.pending(user).select_related("subscription").first()
    linked = attempt.subscription if attempt and attempt.subscription_id else None
    retry = retry_index(request.GET.get("retry", "0"))
    auto_verify = bool(attempt and attempt.order_id and not linked and retry is not None
                       and request.GET.get("returned") == "1")
    checkout_url = attempt.checkout_url if (can_buy and attempt and not linked and not auto_verify
        and request.GET.get("pending") != "1" and not attempt.last_checked_at
        and square_pilot.safe_url(attempt.checkout_url)) else ""
    response = render(request, "billing/checkout.html", {
        "attempt": attempt, "linked": linked, "can_buy": can_buy, "checkout_url": checkout_url,
        "verified": bool(linked and active_subscription(user) == linked),
        "terms_version": os.getenv("SQUARE_PRO_PUBLIC_TERMS_VERSION", ""),
        "auto_verify": auto_verify, "retry": retry,
        "auto_delay": AUTO_DELAYS[retry] if auto_verify else 0})
    response["Referrer-Policy"] = "same-origin"
    return response
