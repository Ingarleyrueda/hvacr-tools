from django.contrib import admin

from .models import DiagnosisResult, DiagnosisSession


@admin.register(DiagnosisSession)
class DiagnosisSessionAdmin(admin.ModelAdmin):
    list_display = ("equipment_brand", "equipment_model", "system_type", "created_at")
    list_filter = ("system_type", "refrigerant")
    search_fields = ("equipment_brand", "equipment_model")


@admin.register(DiagnosisResult)
class DiagnosisResultAdmin(admin.ModelAdmin):
    list_display = ("session", "created_at")
