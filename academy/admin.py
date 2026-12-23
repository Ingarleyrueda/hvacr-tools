from django.contrib import admin

from .models import Enrollment, Lesson, Mundo


@admin.register(Mundo)
class MundoAdmin(admin.ModelAdmin):
    list_display = ("order", "name", "slug")
    list_display_links = ("name",)
    list_editable = ("order",)
    search_fields = ("name", "description")


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("title", "mundo", "order", "published")
    list_filter = ("published", "mundo")
    list_editable = ("order", "published")
    search_fields = ("title", "content")


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("user", "mundo", "started_at", "completed_at")
    list_filter = ("mundo",)
