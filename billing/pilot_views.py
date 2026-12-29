from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from . import square_pilot
from .access import active_subscription
from .models import SquarePilotCheckout


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def pilot(request):
    if not square_pilot.allowed(request.user):
        raise PermissionDenied
    enabled = square_pilot.configured()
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
            messages.error(request, str(exc))
        return redirect("square_pilot")
    attempt = SquarePilotCheckout.objects.select_related("subscription").filter(user=request.user).first()
    linked = attempt.subscription if attempt and attempt.subscription_id else None
    checkout_url = attempt.checkout_url if (enabled and attempt and not linked
                                           and square_pilot.safe_url(attempt.checkout_url)) else ""
    is_student = square_pilot.student_allowed(request.user)
    auto_verify = bool(is_student and enabled and attempt and attempt.order_id and not linked
                       and request.GET.get("returned") == "1")
    response = render(request, "billing/pilot.html", {"enabled": enabled, "attempt": attempt,
                  "student_pilot": is_student, "auto_verify": auto_verify,
                  "checkout_url": checkout_url, "linked": linked,
                  "verified_access": bool(linked and active_subscription(request.user) == linked)})
    # Same-origin POSTs need a Referer when Origin is absent (Django HTTPS CSRF).
    # External checkout already has rel=noreferrer; never disclose it cross-origin.
    response["Referrer-Policy"] = "same-origin"
    return response
