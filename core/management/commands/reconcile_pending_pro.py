from django.core.management.base import BaseCommand
from django.db.models import F

from billing import public_checkout, square_pilot
from billing.models import SquarePilotCheckout


class Command(BaseCommand):
    help = "Verify up to five pending commercial checkouts, without creating charges or links."

    def handle(self, *args, **options):
        if not square_pilot.configured():
            self.stdout.write("Square reconciliation is disabled.")
            return
        pending = (SquarePilotCheckout.objects.filter(commercial_consent_at__isnull=False,
            subscription__isnull=True, order_id__isnull=False).select_related("user")
            .order_by(F("last_checked_at").asc(nulls_first=True), "pk")[:5])
        checked = verified = 0
        for attempt in pending:
            if not public_checkout.existing_user(attempt.user):
                continue
            try:
                public_checkout.reserve_check(attempt.user)
                checked += 1
                square_pilot.verify(attempt.user, commercial=True)
                verified += 1
            except square_pilot.PilotError:
                continue
        self.stdout.write(f"Checked: {checked}; verified: {verified}. No charges or links created.")
