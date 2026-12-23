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
