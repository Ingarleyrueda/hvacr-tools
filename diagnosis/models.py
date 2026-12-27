from django.conf import settings
from django.db import models


class DiagnosisSession(models.Model):
    class Refrigerant(models.TextChoices):
        R410A = "R-410A", "R-410A"
        R32 = "R-32", "R-32"
        R22 = "R-22", "R-22"
        R134A = "R-134a", "R-134a"
        OTHER = "other", "Otro"

    class SystemType(models.TextChoices):
        RESIDENTIAL = "residential", "Residencial"
        COMERCIAL = "commercial", "Comercial"
        SPLIT = "split", "Split"
        INVERTER = "inverter", "Inverter"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="diagnosis_sessions",
    )
    equipment_brand = models.CharField(max_length=80)
    equipment_model = models.CharField(max_length=120)
    refrigerant = models.CharField(max_length=20, choices=Refrigerant.choices, default=Refrigerant.R410A)
    system_type = models.CharField(
        max_length=20,
        choices=SystemType.choices,
        default=SystemType.COMERCIAL,
    )
    symptoms = models.JSONField(default=list)
    readings = models.JSONField(default=dict)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.equipment_brand} {self.equipment_model} @ {self.created_at:%Y-%m-%d %H:%M}"


class DiagnosisResult(models.Model):
    session = models.OneToOneField(DiagnosisSession, on_delete=models.CASCADE, related_name="result")
    checklist = models.JSONField(default=dict)
    safety_notes = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)


class TechnicalGuideRun(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="technical_guide_runs")
    guide_slug = models.SlugField(max_length=60)
    equipment = models.CharField("Marca / modelo o referencia", max_length=120, blank=True)
    safety = models.CharField("¿Existe una condición insegura?", max_length=10, choices=[
        ("unknown", "No evaluado"), ("yes", "Sí, condición insegura"), ("no", "No observada")], default="unknown")
    checks = models.JSONField(default=dict)
    observations = models.TextField("Observaciones generales", max_length=1800, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-pk"]
