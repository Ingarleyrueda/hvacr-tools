from django.conf import settings

from .models import Subscription


def active_subscription(user):
    return Subscription.objects.filter(user=user, status=Subscription.Status.ACTIVE).first()


def has_access(user):
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if settings.PILOT_ACCESS:
        return True
    return active_subscription(user) is not None
