from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from . import square_cancel, square_pilot


@never_cache
@login_required
@require_http_methods(["GET","POST"])
def manage_subscription(request):
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "cancel" and request.POST.get("confirm") == "on":
                link = square_cancel.cancel(request.user)
                if link.cancel_effective_on or link.status == "canceled":
                    messages.success(request, "Square confirmó la cancelación de la renovación.")
                else:
                    messages.warning(request, "La cancelación sigue pendiente de confirmación. Consulta el estado o contacta soporte.")
            elif action == "refresh":
                square_cancel.refresh(request.user)
                messages.success(request, "Estado consultado en Square.")
            else:
                messages.error(request, "Confirma tu decisión antes de cancelar.")
        except square_pilot.PilotError as exc:
            messages.warning(request, str(exc))
        return redirect("manage_subscription")
    link = square_cancel.owned(request.user).first()
    return render(request, "billing/manage_subscription.html", {"link":link,"cancel_enabled":square_cancel.enabled()})
