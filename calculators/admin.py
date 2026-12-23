from django.contrib import admin

from .models import CalculationRun


@admin.register(CalculationRun)
class CalculationRunAdmin(admin.ModelAdmin):
    list_display = ("calculator_name", "user", "created_at")
    list_filter = ("calculator_slug",)
    search_fields = ("calculator_name", "calculator_slug")
