from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
from core.mentorship import can_mentor
from core.assistant_views import ai_allowed, ai_available
from .models import MembershipInterest, SquarePilotCheckout, Subscription
from . import square_pilot, public_checkout, square_cancel
from .access import active_subscription, has_pro_access, PRO_PLAN_CODE, PRO_PRICE_USD, PRO_MONTHLY_AI_LIMIT, PRO_DAILY_AI_LIMIT
from academy.booking import booking_url
from .programs import current_program

# These mentoring programs are managed separately from monthly software subscriptions.
TIERS = [
    ("single", "Mentoría 1 a 1 personalizada", "$100 USD", ["30 minutos por Zoom", "Sesión enfocada en tu necesidad empresarial"]),
    ("six_month", "Acompañamiento de 6 meses", "$3,000 USD", ["Mentorías 1 a 1 por mundo", "Acompañamiento durante seis meses", "Agenda según lo acordado con el mentor"]),
    ("implementation", "Acompañamiento + implementación", "$12,000 USD", ["Acompañamiento durante seis meses", "Mentorías 1 a 1", "Oportunidad de visita presencial de tres días para implementación"]),
]


@require_http_methods(["GET", "POST"])
def memberships(request):
    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect("login")
        action = request.POST.get("action")
        tier = request.POST.get("tier")
        if action == "interest" and tier in {item[0] for item in TIERS} and request.POST.get("consent") == "on":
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
    program = current_program(request.user)
    pro_access = has_pro_access(request.user)
    student_pilot = square_pilot.student_allowed(request.user) and square_pilot.configured()
    prior_checkout = bool(student_pilot and (
        SquarePilotCheckout.objects.filter(user=request.user).exists()
        or Subscription.objects.filter(user=request.user, provider="square", plan__code=PRO_PLAN_CODE).exists()
    ))
    guest_cap = public_checkout.capacity() if not request.user.is_authenticated else 0
    guest_offer = bool(guest_cap and SquarePilotCheckout.objects.filter(commercial_consent_at__isnull=False).count() < guest_cap)
    return render(request, "billing/memberships.html", {
        "tiers": TIERS, "interest": interest, "subscription": subscription,
        "program": program, "booking_url": booking_url() if not program else "",
        "pro_access": pro_access,
        "pro_ai_available": bool(pro_access and ai_available() and ai_allowed(request.user)),
        "student_pilot": student_pilot, "prior_checkout": prior_checkout,
        "commercial_existing": public_checkout.existing_user(request.user),
        "manageable_subscription": square_cancel.owned(request.user).exists(),
        "commercial_offer": public_checkout.can_buy(request.user),
        "commercial_guest_offer": guest_offer,
        "pro_price": PRO_PRICE_USD, "pro_monthly_limit": PRO_MONTHLY_AI_LIMIT,
        "pro_daily_limit": PRO_DAILY_AI_LIMIT,
    })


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
