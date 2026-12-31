"""Real row-lock regressions, executed only on isolated PostgreSQL test databases."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import connection, connections, close_old_connections
from django.test import TransactionTestCase
from django.utils import timezone

from billing import public_checkout, square_pilot, square_cancel
from billing.models import Plan, SquarePilotCheckout, Subscription
from core.assistant import reserve_usage, AssistantLimit
from core.models import AssistantQuota


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL row locks")
class CommercialConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.plan = Plan.objects.create(code="mensual", name="Pro", price_usd=29)
        self.first = User.objects.create_user("concurrent-a")
        self.second = User.objects.create_user("concurrent-b")
        self.env = {
            "SQUARE_PRO_PILOT_ENABLED":"1", "SQUARE_PRO_SYNC_ENABLED":"1",
            "SQUARE_PRO_ACCESS_TOKEN":"mock-only", "SQUARE_PRO_LOCATION_ID":"LOC",
            "SQUARE_PRO_PLAN_VARIATION_ID":"VAR", "SQUARE_MERCHANT_ID":"MERCHANT",
            "SQUARE_PRO_PUBLIC_TERMS_VERSION":"ignicion-2026-12-30-v1",
            "SQUARE_PRO_SELF_CANCEL_ENABLED":"1", "FDLV_AI_PRO_ENABLED":"1",
            "FDLV_AI_PRO_MONTHLY_CAP":"100", "FDLV_AI_PRO_DAILY_CAP":"10",
        }

    def race(self, function, ids):
        barrier = Barrier(len(ids))
        def run(user_id):
            close_old_connections()
            try:
                user = User.objects.get(pk=user_id)
                barrier.wait(timeout=10)
                return function(user)
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=len(ids)) as pool:
            futures = [pool.submit(run, pk) for pk in ids]
            return [future.result(timeout=30) for future in futures]

    def test_two_buyers_cannot_consume_one_available_slot(self):
        def reserve(user):
            try:
                return public_checkout.reserve_attempt(user, "LOC", "VAR").pk
            except square_pilot.PilotError:
                return None
        with patch.dict("os.environ", self.env), patch("billing.public_checkout.capacity", return_value=1):
            results = self.race(reserve, [self.first.pk, self.second.pk])
        self.assertEqual(sum(value is not None for value in results), 1)
        self.assertEqual(SquarePilotCheckout.objects.count(), 1)

    def test_simultaneous_checkout_for_one_account_creates_one_provider_link(self):
        with patch.dict("os.environ", self.env), patch("billing.public_checkout.capacity", return_value=2), patch(
            "billing.square_pilot.verify_plan"), patch("billing.square_pilot.api",
            return_value={"payment_link":{"id":"LINK","order_id":"ORDER","url":"https://square.link/u/test"}}) as api:
            results = self.race(lambda user: square_pilot.start(user, commercial=True).pk,
                                [self.first.pk, self.first.pk])
        self.assertEqual(results[0], results[1])
        self.assertEqual(SquarePilotCheckout.objects.count(),1)
        api.assert_called_once()

    def test_two_cancellations_only_send_one_external_post(self):
        now = timezone.now()
        subscription = Subscription.objects.create(user=self.first, plan=self.plan, provider="square",
            provider_customer_id="CUSTOMER", provider_subscription_id="SUB", status="active",
            current_period_start=now-timedelta(days=1), current_period_end=now+timedelta(days=28))
        SquarePilotCheckout.objects.create(user=self.first, location_id="LOC", variation_id="VAR",
            order_id="ORDER", subscription=subscription, verified_at=now)
        remote = {"id":"SUB","customer_id":"CUSTOMER","location_id":"LOC","plan_variation_id":"VAR",
            "status":"ACTIVE","timezone":"UTC","start_date":(now.date()-timedelta(days=1)).isoformat(),
            "charged_through_date":(now.date()+timedelta(days=27)).isoformat()}
        scheduled = dict(remote, canceled_date=(now.date()+timedelta(days=28)).isoformat())
        with patch.dict("os.environ", self.env),patch("billing.square_pilot.record",return_value=remote),patch(
            "billing.square_pilot.api",return_value={"subscription":scheduled}) as api:
            self.race(lambda user: square_cancel.cancel(user).pk,[self.first.pk,self.first.pk])
        api.assert_called_once_with("POST","/v2/subscriptions/SUB/cancel")
        subscription.refresh_from_db()
        self.assertIsNotNone(subscription.cancel_requested_at)
        self.assertIsNotNone(subscription.cancel_effective_on)

    def test_two_requests_compete_for_final_global_ai_slot(self):
        today = timezone.localdate()
        AssistantQuota.objects.create(key=f"pro-day:{today:%Y-%m-%d}", count=9)
        def consume(user):
            try:
                reserve_usage(user.pk, commercial=True)
                return True
            except AssistantLimit:
                return False
        with patch.dict("os.environ", self.env):
            results = self.race(consume, [self.first.pk, self.second.pk])
        self.assertEqual(sum(results),1)
        self.assertEqual(AssistantQuota.objects.get(key=f"pro-day:{today:%Y-%m-%d}").count,10)
