from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
from core.mentorship import can_mentor
from .models import MembershipInterest
from .access import active_subscription

# Illustrative proposals only; never product identifiers or prices for an actual checkout.
TIERS = [
    ("tools", "Herramientas", "$29 USD/mes", ["Herramientas empresariales y HVAC/R", "Indicadores y comunidad"]),
    ("academy", "Academia + herramientas", "$97 USD/mes", ["Formación y herramientas", "Asistentes y seguimiento"]),
    ("mentorship", "Mentoría personalizada", "$10,000 USD", ["Acompañamiento personalizado", "Plan de acción y panel del mentor"]),
]


@require_http_methods(["GET", "POST"])
def memberships(request):
    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect("login")
        action = request.POST.get("action")
        tier = request.POST.get("tier")
        if action == "interest" and tier in MembershipInterest.Tier.values and request.POST.get("consent") == "on":
            MembershipInterest.objects.update_or_create(user=request.user, defaults={"tier": tier, "status": MembershipInterest.Status.PENDING})
            messages.success(request, "Interés registrado. No se ha contratado ni cobrado nada.")
        elif action == "withdraw":
            MembershipInterest.objects.filter(user=request.user).update(status=MembershipInterest.Status.WITHDRAWN)
            messages.success(request, "Solicitud de información retirada.")
        else:
            messages.error(request, "Selecciona un plan y confirma tu interés sin compromiso.")
        return redirect("memberships")
    interest = MembershipInterest.objects.filter(user=request.user).first() if request.user.is_authenticated else None
    subscription = active_subscription(request.user) if request.user.is_authenticated else None
    return render(request, "billing/memberships.html", {"tiers": TIERS, "interest": interest, "subscription": subscription})


@login_required
@require_http_methods(["GET", "POST"])
def membership_requests(request):
    if not can_mentor(request.user):
        raise PermissionDenied
    if request.method == "POST":
        pk = request.POST.get("id", "")
        if pk.isdigit():
            MembershipInterest.objects.filter(pk=int(pk), status=MembershipInterest.Status.PENDING).update(status=MembershipInterest.Status.REVIEWED)
        return redirect("membership_requests")
    page = Paginator(MembershipInterest.objects.exclude(status=MembershipInterest.Status.WITHDRAWN).select_related("user").order_by("-updated_at"), 25).get_page(request.GET.get("page"))
    return render(request, "billing/membership_requests.html", {"page": page})
