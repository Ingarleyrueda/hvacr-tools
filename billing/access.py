from django.conf import settings
from django.utils import timezone

from .models import Subscription
from .programs import current_program

PRO_PLAN_CODE = "mensual"
PRO_PRICE_USD = 29
PRO_MONTHLY_AI_LIMIT = 100
PRO_DAILY_AI_LIMIT = 10


def active_subscription(user):
    if not user or not user.is_authenticated or not user.is_active:
        return None
    now = timezone.now()
    return Subscription.objects.filter(
        user=user, plan__code=PRO_PLAN_CODE, plan__active=True,
        status=Subscription.Status.ACTIVE,
        current_period_start__lte=now, current_period_end__gt=now,
    ).select_related("plan").first()


def has_pro_access(user):
    """Paid AI access never follows the general pilot flag."""
    if not user or not user.is_authenticated or not user.is_active:
        return False
    if user.is_staff:
        return True
    program = current_program(user)
    return bool(program and program.package) or active_subscription(user) is not None


def has_access(user):
    if not user or not user.is_authenticated or not user.is_active:
        return False
    return settings.PILOT_ACCESS or has_pro_access(user)


def has_assessment_access(user):
    return bool(user and user.is_authenticated and user.is_active)
