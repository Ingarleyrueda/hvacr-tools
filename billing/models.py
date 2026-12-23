from decimal import Decimal

from django.conf import settings
from django.db import models


class Plan(models.Model):
    class Interval(models.TextChoices):
        MONTHLY = "monthly", "Mensual"
        ANNUAL = "annual", "Anual"

    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=120)
    interval = models.CharField(max_length=20, choices=Interval.choices, default=Interval.MONTHLY)
    price_usd = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    credits = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True)
    active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.get_interval_display()})"


class Subscription(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Activa"
        TRIALING = "trialing", "Prueba"
        PAST_DUE = "past_due", "Pago vencido"
        CANCELED = "canceled", "Cancelada"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="subscriptions")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="subscriptions")
    provider = models.CharField(max_length=30, default="square")
    provider_customer_id = models.CharField(max_length=120, blank=True)
    provider_subscription_id = models.CharField(max_length=120, blank=True, unique=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.TRIALING)
    current_period_start = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class PaymentEvent(models.Model):
    provider = models.CharField(max_length=30, default="square")
    event_id = models.CharField(max_length=120)
    event_type = models.CharField(max_length=120, blank=True)
    subscription = models.ForeignKey(Subscription, on_delete=models.SET_NULL, null=True, blank=True, related_name="events")
    payload = models.JSONField(default=dict)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("provider", "event_id")]


class MembershipInterest(models.Model):
    """Non-binding expressions of interest; never a subscription or a payment."""
    class Tier(models.TextChoices):
        SINGLE = "single", "Mentoría 1 a 1 — $100"
        SIX_MONTH = "six_month", "Acompañamiento de 6 meses — $3,000"
        IMPLEMENTATION = "implementation", "Acompañamiento + visita — $12,000"
        TOOLS = "tools", "Herramientas (propuesta anterior)"
        ACADEMY = "academy", "Academia + herramientas (propuesta anterior)"
        MENTORSHIP = "mentorship", "Mentoría personalizada (propuesta anterior)"

    class Status(models.TextChoices):
        PENDING = "pending", "Solicitada"
        REVIEWED = "reviewed", "Revisada por el mentor"
        WITHDRAWN = "withdrawn", "Retirada"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="membership_interest")
    tier = models.CharField(max_length=20, choices=Tier.choices)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING)
    updated_at = models.DateTimeField(auto_now=True)
