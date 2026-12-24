from django.conf import settings
from django.db import models


class Mundo(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField()
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return self.name


class Lesson(models.Model):
    mundo = models.ForeignKey(Mundo, on_delete=models.CASCADE, related_name="lessons")
    title = models.CharField(max_length=160)
    order = models.PositiveIntegerField(default=0)
    content = models.TextField(blank=True)
    video_url = models.URLField(blank=True)
    published = models.BooleanField(default=True)

    class Meta:
        ordering = ["mundo", "order", "id"]

    def __str__(self):
        return self.title


class Enrollment(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="enrollments")
    mundo = models.ForeignKey(Mundo, on_delete=models.CASCADE, related_name="enrollments")
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("user", "mundo")]


class MentoringRequest(models.Model):
    class Mode(models.TextChoices):
        SINGLE = "single", "Sesión individual de $100"
        PACKAGE = "package", "Sesión como parte de acompañamiento"

    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente de coordinación"
        REVIEWED = "reviewed", "Revisada por el mentor"
        WITHDRAWN = "withdrawn", "Retirada"
        APPROVED = "approved", "Autorizada para coordinar"
        COMPLETED = "completed", "Realizada"
        DECLINED = "declined", "No autorizada"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mentoring_requests")
    mundo = models.ForeignKey(Mundo, on_delete=models.PROTECT, related_name="mentoring_requests")
    assignment = models.ForeignKey("billing.ProgramAssignment", null=True, blank=True, on_delete=models.SET_NULL, related_name="mentoring_requests")
    completed_on = models.DateField(null=True, blank=True)
    session_summary = models.CharField(max_length=1200, blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_mentoring_requests")
    mode = models.CharField(max_length=12, choices=Mode.choices)
    goal = models.CharField("¿Qué quieres mejorar?", max_length=500)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [models.UniqueConstraint(fields=["user", "mundo", "mode"], condition=models.Q(status="pending"), name="one_pending_mentoring_request")]


class BookingConfiguration(models.Model):
    """Public booking URL intentionally activated only after the mentor validates the service."""
    singleton = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    single_session_url = models.URLField(max_length=500, blank=True)
