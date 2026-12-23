from django.contrib import admin

from .models import PaymentEvent, Plan, Subscription


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "interval", "price_usd", "credits", "active")
    list_editable = ("active",)
    search_fields = ("name", "code")


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("user", "plan", "status", "current_period_end", "updated_at")
    list_filter = ("status", "plan", "provider")
    search_fields = ("user__username", "provider_subscription_id")


@admin.register(PaymentEvent)
class PaymentEventAdmin(admin.ModelAdmin):
    list_display = ("provider", "event_id", "event_type", "received_at")
    list_filter = ("provider", "event_type")
    search_fields = ("event_id", "event_type")
