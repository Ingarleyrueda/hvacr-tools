from decimal import Decimal
import uuid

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
    cancel_requested_at = models.DateTimeField(null=True, blank=True)
    cancel_effective_on = models.DateField(null=True, blank=True)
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


class ProgramAssignment(models.Model):
    """A manually verified purchase; independent of payment and subscription records."""
    class Tier(models.TextChoices):
        SINGLE = "single", "Mentoría individual — $100"
        SIX_MONTH = "six_month", "Acompañamiento — $3,000"
        IMPLEMENTATION = "implementation", "Acompañamiento + implementación — $12,000"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="program_assignments")
    tier = models.CharField(max_length=20, choices=Tier.choices)
    starts_on = models.DateField()
    ends_on = models.DateField(null=True, blank=True, help_text="Fecha de vencimiento (exclusiva).")
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="assigned_programs")
    assigned_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-assigned_at", "-pk"]
        constraints = [
            models.UniqueConstraint(fields=["user"], condition=models.Q(ended_at__isnull=True), name="one_open_program_per_student"),
            models.CheckConstraint(condition=models.Q(ends_on__isnull=True) | models.Q(ends_on__gt=models.F("starts_on")), name="program_end_after_start"),
        ]

    @property
    def effective(self):
        from django.utils import timezone
        today = timezone.localdate()
        return self.ended_at is None and self.starts_on <= today and (self.ends_on is None or today < self.ends_on)

    @property
    def package(self):
        return self.tier in (self.Tier.SIX_MONTH, self.Tier.IMPLEMENTATION)

    @property
    def status_label(self):
        from django.utils import timezone
        today = timezone.localdate()
        if self.ended_at:
            return "Cerrado"
        if self.starts_on > today:
            return "Programado"
        if self.ends_on and self.ends_on <= today:
            return "Vencido"
        if not self.package and self.mentoring_requests.filter(status="completed").exists():
            return "Sesión utilizada"
        return "Activo"


class SquarePilotCheckout(models.Model):
    """One durable production checkout attempt per user; no automatic retries of payment."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="square_pilot_checkout")
    attempt_key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    location_id = models.CharField(max_length=120)
    variation_id = models.CharField(max_length=120)
    link_id = models.CharField(max_length=255, blank=True)
    order_id = models.CharField(max_length=255, null=True, blank=True, unique=True)
    checkout_url = models.URLField(max_length=500, blank=True)
    subscription = models.OneToOneField(Subscription, null=True, blank=True, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    commercial_consent_at = models.DateTimeField(null=True, blank=True)
    commercial_terms_version = models.CharField(max_length=80, blank=True)
    last_checked_at = models.DateTimeField(null=True, blank=True)
