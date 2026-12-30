from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from . import square_pilot
from .access import active_subscription, PRO_PLAN_CODE, has_pro_access
from .models import SquarePilotCheckout, Subscription


# Six bounded attempts spanning about 90 seconds. A retry only verifies an
# existing checkout; it cannot create a link or submit a payment.
AUTO_DELAYS = (4000, 7000, 12000, 18000, 24000, 30000)


def retry_index(value):
    return int(value) if isinstance(value, str) and value in tuple(map(str, range(len(AUTO_DELAYS)))) else None


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def pilot(request):
    if not square_pilot.allowed(request.user):
        raise PermissionDenied
    enabled = square_pilot.configured()
    is_student = square_pilot.student_allowed(request.user)
    if request.method == "POST":
        try:
            if not enabled:
                raise square_pilot.PilotError("El piloto está deshabilitado.")
            action = request.POST.get("action")
            if action == "start" and request.POST.get("confirm") == "on":
                square_pilot.start(request.user)
                messages.success(request, "Enlace privado preparado. Aún no se ha cobrado nada.")
            elif action == "verify":
                square_pilot.verify(request.user)
                messages.success(request, "Estado de la suscripción consultado en Square.")
            else:
                raise square_pilot.PilotError("Debes confirmar la creación del enlace privado.")
        except square_pilot.PilotError as exc:
            retry = retry_index(request.POST.get("auto_retry"))
            if (enabled and is_student and request.POST.get("action") == "verify" and retry is not None
                    and SquarePilotCheckout.objects.filter(user=request.user, order_id__isnull=False,
                                                           subscription__isnull=True).exists()):
                if retry + 1 < len(AUTO_DELAYS):
                    return redirect(reverse("square_pilot") + f"?returned=1&retry={retry+1}")
                messages.warning(request, "Square todavía no confirmó el pago. No vuelvas a pagar; puedes verificarlo más tarde.")
                return redirect(reverse("square_pilot") + "?pending=1")
            messages.error(request, str(exc))
        return redirect("square_pilot")
    attempt = SquarePilotCheckout.objects.select_related("subscription").filter(user=request.user).first()
    linked = attempt.subscription if attempt and attempt.subscription_id else None
    existing_membership = Subscription.objects.filter(
        user=request.user, provider="square", plan__code=PRO_PLAN_CODE
    ).exists()
    can_start = not existing_membership and not (is_student and has_pro_access(request.user))
    checkout_url = attempt.checkout_url if (enabled and attempt and not linked and can_start
                                           and square_pilot.safe_url(attempt.checkout_url)) else ""
    retry = retry_index(request.GET.get("retry", "0"))
    auto_verify = bool(is_student and enabled and attempt and attempt.order_id and not linked
                       and request.GET.get("returned") == "1" and retry is not None)
    pending = bool(is_student and not linked and request.GET.get("pending") == "1")
    if auto_verify or pending:
        checkout_url = ""
    response = render(request, "billing/pilot.html", {"enabled": enabled, "attempt": attempt,
                  "student_pilot": is_student, "auto_verify": auto_verify, "retry": retry,
                  "auto_delay": AUTO_DELAYS[retry] if auto_verify else 0, "pending": pending,
                  "checkout_url": checkout_url, "linked": linked, "can_start": can_start,
                  "verified_access": bool(linked and active_subscription(request.user) == linked)})
    # Same-origin POSTs need a Referer when Origin is absent (Django HTTPS CSRF).
    # External checkout already has rel=noreferrer; never disclose it cross-origin.
    response["Referrer-Policy"] = "same-origin"
    return response
