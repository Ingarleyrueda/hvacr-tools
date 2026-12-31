from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone

from .models import Plan, Subscription, SquarePilotCheckout


class ReconcileProCommandTests(TestCase):
    def test_checks_verified_links_only_and_reconciles_pending(self):
        plan = Plan.objects.create(code="mensual", name="PRO", price_usd=29)
        user = User.objects.create_user("linked")
        link = Subscription.objects.create(user=user, plan=plan, provider_customer_id="CUS",
                                           provider_subscription_id="SUB", status="active")
        SquarePilotCheckout.objects.create(user=user, location_id="LOC", variation_id="VAR",
                                           subscription=link, verified_at=timezone.now())
        other = User.objects.create_user("unverified")
        Subscription.objects.create(user=other, plan=plan, provider_customer_id="OTHER",
                                    provider_subscription_id="OTHER-SUB", status="active")
        env = {"SQUARE_PRO_SYNC_ENABLED":"1", "SQUARE_PRO_ACCESS_TOKEN":"fake",
               "SQUARE_PRO_LOCATION_ID":"LOC", "SQUARE_PRO_PLAN_VARIATION_ID":"VAR"}
        with patch.dict("os.environ", env), patch("billing.square_pilot.configured", return_value=True), \
             patch("billing.square_reconcile.reconcile_event", return_value=(link, True)) as reconcile, \
             patch("core.management.commands.reconcile_pro.call_command") as pending:
            output = StringIO()
            call_command("reconcile_pro", stdout=output)
            reconcile.assert_called_once_with("subscription.updated", "SUB")
            pending.assert_called_once()
            self.assertIn("Linked: 1; changed: 1; failed: 0", output.getvalue())
            from .square_reconcile import ReconcileError
            reconcile.side_effect = ReconcileError("unavailable")
            with self.assertRaises(CommandError):
                call_command("reconcile_pro", stdout=StringIO())

    def test_missing_configuration_is_visible_failure(self):
        with patch("billing.square_reconcile.enabled", return_value=False):
            with self.assertRaises(CommandError):
                call_command("reconcile_pro", stdout=StringIO())
