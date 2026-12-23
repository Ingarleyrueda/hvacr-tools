from django.conf import settings
from django.db import models


class CalculationRun(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="calculation_runs",
        null=True,
        blank=True,
    )
    calculator_slug = models.CharField(max_length=60)
    calculator_name = models.CharField(max_length=120)
    inputs = models.JSONField(default=dict)
    results = models.JSONField(default=dict)
    assumptions = models.JSONField(default=list)
    warnings = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.calculator_name} @ {self.created_at:%Y-%m-%d %H:%M}"
