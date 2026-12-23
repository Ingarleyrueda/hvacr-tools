from django.conf import settings
from django.contrib.auth.decorators import login_required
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
            "lesson_count": Lesson.objects.count(),
        },
    )
