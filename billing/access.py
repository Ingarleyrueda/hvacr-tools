from django.conf import settings

from .models import Subscription
from .programs import current_program


def active_subscription(user):
    return Subscription.objects.filter(user=user, status=Subscription.Status.ACTIVE).first()


def has_access(user):
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if settings.PILOT_ACCESS:
        return True
    program = current_program(user)
    return bool(program and program.package) or active_subscription(user) is not None


def has_assessment_access(user):
    return has_access(user) or current_program(user) is not None
