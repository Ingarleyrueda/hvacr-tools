from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import redirect
from django.views.decorators.http import require_http_methods
from django.utils import timezone

from .forms import AssessmentForm, MetricsForm, QuoteForm
from .models import AREAS, BusinessAssessment, BusinessQuote, MonthlyBusinessMetrics
from django.shortcuts import render

from accounts.models import Profile

from academy.models import Lesson, Mundo
from billing.access import active_subscription, has_access
from billing.models import Plan
from calculators.definitions import REGISTRY
from diagnosis.models import DiagnosisSession
from calculators.models import CalculationRun


def home(request):
    return render(
        request,
        "core/home.html",
        {
            "mundos": Mundo.objects.order_by("order"),
            "calculators": REGISTRY,
            "pilot_access": settings.PILOT_ACCESS,
        },
    )


@login_required
def dashboard(request):
    return render(
        request,
        "core/dashboard.html",
        {
            "has_access": has_access(request.user),
            "pilot_access": settings.PILOT_ACCESS,
            "plan": Plan.objects.filter(code="mensual", active=True).first(),
            "subscription": active_subscription(request.user),
            "profile": Profile.objects.get_or_create(user=request.user)[0],
            "recent_runs": CalculationRun.objects.filter(user=request.user)[:5],
            "recent_sessions": DiagnosisSession.objects.filter(user=request.user)[:5],
            "lesson_count": Lesson.objects.filter(published=True).count(),
            "assessment": BusinessAssessment.objects.filter(user=request.user).first(),
            "assessment_count": BusinessAssessment.objects.filter(user=request.user).count(),
            "latest_quote": BusinessQuote.objects.filter(user=request.user).first(),
            "quote_count": BusinessQuote.objects.filter(user=request.user).count(),
            "metrics": MonthlyBusinessMetrics.objects.filter(user=request.user).first(),
            "worlds_started": request.user.enrollments.count(),
            "worlds_total": Mundo.objects.count(),
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def assessment(request):
    if not has_access(request.user):
        messages.error(request, "Necesitas acceso activo para usar esta herramienta.")
        return redirect("dashboard")
    if request.method == "POST":
        form = AssessmentForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.user = request.user
            item.save()
            messages.success(request, "Diagnóstico guardado en tu historial.")
            return redirect("assessment")
    else:
        profile = Profile.objects.filter(user=request.user).first()
        form = AssessmentForm(initial={"entrepreneur": request.user.get_full_name(), "company": profile.business_name if profile else ""})
    history = BusinessAssessment.objects.filter(user=request.user)
    return render(request, "core/assessment.html", {"form": form, "area_fields": [form[key] for key, _, _ in AREAS], "history": history[:12], "latest": history.first()})


@login_required
@require_http_methods(["GET", "POST"])
def quote(request):
    if not has_access(request.user):
        messages.error(request, "Necesitas acceso activo para usar esta herramienta.")
        return redirect("dashboard")
    if request.method == "POST":
        form = QuoteForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.user = request.user
            item.save()
            messages.success(request, "Cotización guardada.")
            return redirect("quote")
    else:
        form = QuoteForm(initial={"materials": 0, "hours": 0, "hourly_cost": 0, "other_costs": 0, "margin": 30})
    history = BusinessQuote.objects.filter(user=request.user)
    return render(request, "core/quote.html", {"form": form, "history": history[:12], "latest": history.first()})


@login_required
@require_http_methods(["GET", "POST"])
def metrics(request):
    if not has_access(request.user):
        messages.error(request, "Necesitas acceso activo para usar esta herramienta.")
        return redirect("dashboard")
    if request.method == "POST":
        form = MetricsForm(request.POST)
        if form.is_valid():
            values = form.cleaned_data.copy()
            month = values.pop("month")
            MonthlyBusinessMetrics.objects.update_or_create(user=request.user, month=month, defaults=values)
            messages.success(request, "Indicadores mensuales guardados.")
            return redirect("dashboard")
    else:
        month = timezone.localdate().replace(day=1)
        existing = MonthlyBusinessMetrics.objects.filter(user=request.user, month=month).first()
        form = MetricsForm(instance=existing, initial={"month": month})
    return render(request, "core/metrics.html", {"form": form, "history": MonthlyBusinessMetrics.objects.filter(user=request.user)[:12]})
