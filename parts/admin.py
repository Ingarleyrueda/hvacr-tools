from django.contrib import admin

from .models import Brand, EquipmentModel, Part


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    search_fields = ("name",)


@admin.register(EquipmentModel)
class EquipmentModelAdmin(admin.ModelAdmin):
    list_display = ("brand", "name", "refrigerant")
    list_filter = ("refrigerant",)
    search_fields = ("brand__name", "name")


@admin.register(Part)
class PartAdmin(admin.ModelAdmin):
    list_display = ("part_number", "description", "equipment_model", "category")
    list_filter = ("category",)
    search_fields = ("part_number", "description", "equipment_model__name")
