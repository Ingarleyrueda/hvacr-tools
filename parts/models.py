from django.db import models


class Brand(models.Model):
    name = models.CharField(max_length=80, unique=True)

    def __str__(self):
        return self.name


class EquipmentModel(models.Model):
    brand = models.ForeignKey(Brand, on_delete=models.CASCADE, related_name="models")
    name = models.CharField(max_length=120)
    refrigerant = models.CharField(max_length=20, blank=True)

    class Meta:
        unique_together = [("brand", "name")]
        ordering = ["brand", "name"]

    def __str__(self):
        return f"{self.brand} {self.name}"


class Part(models.Model):
    equipment_model = models.ForeignKey(EquipmentModel, on_delete=models.CASCADE, related_name="parts")
    part_number = models.CharField(max_length=80)
    description = models.CharField(max_length=200)
    category = models.CharField(max_length=80, blank=True)
    supplier_url = models.URLField(blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["part_number"]
        unique_together = [("equipment_model", "part_number")]

    def __str__(self):
        return f"{self.part_number} — {self.description}"
