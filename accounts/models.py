from django.conf import settings
from django.db import models


class Profile(models.Model):
    class UserType(models.TextChoices):
        TECHNICIAN = "technician", "Técnico"
        BUSINESS_OWNER = "business_owner", "Dueño de empresa"
        ADMIN = "admin", "Administrador"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    user_type = models.CharField(max_length=20, choices=UserType.choices, default=UserType.TECHNICIAN)
    business_name = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user} ({self.get_user_type_display()})"


class PasswordResetBucket(models.Model):
    """Hourly limits; email addresses are keyed hashes, not stored directly."""
    hour = models.BigIntegerField(db_index=True)
    key = models.CharField(max_length=64)
    count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["hour", "key"], name="one_recovery_bucket")]
