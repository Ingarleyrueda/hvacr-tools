"""Reconcile existing PRO entitlements and pending checkouts without charging."""
import os

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from billing import square_pilot, square_reconcile
from billing.access import PRO_PLAN_CODE
from billing.models import Subscription


class Command(BaseCommand):
    help = "Reconcile linked Square PRO subscriptions and pending commercial checkouts."

    def handle(self, *args, **options):
        if not square_reconcile.enabled() or not square_pilot.configured() or not all(
            os.getenv(key, "").strip() for key in square_reconcile.KEYS
        ):
            raise CommandError("Square reconciliation is not configured.")
        links = list(Subscription.objects.filter(
            provider="square", plan__code=PRO_PLAN_CODE, plan__price_usd=29,
            plan__interval="monthly", plan__active=True,
            squarepilotcheckout__verified_at__isnull=False,
        ).exclude(provider_subscription_id="").exclude(provider_customer_id="")
            .exclude(status=Subscription.Status.CANCELED)
            .order_by("pk").values_list("provider_subscription_id", flat=True)[:101])
        if len(links) > 100:
            raise CommandError("More than 100 linked memberships; review reconciliation capacity.")
        checked = changed = failed = 0
        for provider_id in links:
            try:
                link, updated = square_reconcile.reconcile_event("subscription.updated", provider_id)
                if link is None:
                    failed += 1
                    continue
                checked += 1
                changed += int(updated)
            except square_reconcile.ReconcileError:
                failed += 1
        call_command("reconcile_pending_pro", stdout=self.stdout)
        self.stdout.write(f"Linked: {checked}; changed: {changed}; failed: {failed}. No charges created.")
        if failed:
            raise CommandError("One or more linked Square subscriptions could not be verified.")
