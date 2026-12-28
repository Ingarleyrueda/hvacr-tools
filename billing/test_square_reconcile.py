import base64
import hashlib
import hmac
import json
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .access import has_pro_access
from .models import PaymentEvent, Plan, Subscription
from .square_reconcile import ReconcileError


@override_settings(PILOT_ACCESS=False)
class SquareReconcileTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user("student")
        self.other = User.objects.create_user("other")
        self.plan = Plan.objects.create(code="mensual", name="Pro", price_usd=29)
        self.link = Subscription.objects.create(user=self.student, plan=self.plan,
                    provider_customer_id="CUS", provider_subscription_id="SUB")
        self.url = "https://ignicionhvacr.com/billing/square/webhook/"
        self.secret = "mock-secret"
        self.env = {"SQUARE_PRO_SYNC_ENABLED":"1", "SQUARE_PRO_LOCATION_ID":"LOC",
                    "SQUARE_PRO_PLAN_VARIATION_ID":"VAR", "SQUARE_WEBHOOK_SIGNATURE_KEY":self.secret,
                    "SQUARE_WEBHOOK_NOTIFICATION_URL":self.url, "SQUARE_MERCHANT_ID":"MERCHANT"}
        today = timezone.now().date()
        self.sub = {"id":"SUB", "customer_id":"CUS","location_id":"LOC","plan_variation_id":"VAR",
                    "status":"ACTIVE","timezone":"UTC","start_date":(today-timedelta(days=5)).isoformat(),
                    "charged_through_date":(today+timedelta(days=24)).isoformat(),"invoice_ids":["INV"]}
        self.invoice = {"id":"INV","subscription_id":"SUB","location_id":"LOC",
                        "primary_recipient":{"customer_id":"CUS"},"status":"PAID",
                        "payment_requests":[{"computed_amount_money":{"amount":2900,"currency":"USD"},
                                             "total_completed_amount_money":{"amount":2900,"currency":"USD"}}]}

    def post(self, event_id="event-1", event_type="subscription.updated", object_id="SUB", signature=True):
        raw = json.dumps({"event_id":event_id,"type":event_type,"merchant_id":"MERCHANT",
                          "data":{"id":object_id,"object":{"fake_payment":2900}}}).encode()
        sig = base64.b64encode(hmac.new(self.secret.encode(),self.url.encode()+raw,hashlib.sha256).digest()).decode()
        return self.client.post(reverse("square_webhook"),raw,content_type="application/json",
                                HTTP_X_SQUARE_HMACSHA256_SIGNATURE=sig if signature else "bad")

    def records(self, kind, obj_id):
        if kind == "subscription":
            return dict(self.sub)
        return dict(self.invoice)

    def test_verified_payment_activates_only_linked_user_and_replay_is_safe(self):
        with patch.dict("os.environ",self.env), patch("billing.square_reconcile.get_record",side_effect=self.records) as get:
            self.assertEqual(self.post(signature=False).status_code,403)
            get.assert_not_called()
            self.assertFalse(has_pro_access(self.student))
            self.assertTrue(self.post().json()["access_changed"])
            self.assertTrue(has_pro_access(self.student))
            self.assertFalse(has_pro_access(self.other))
            self.assertFalse(self.post().json()["access_changed"])
            self.assertEqual(get.call_count,2)
            self.assertEqual(PaymentEvent.objects.get().subscription_id,self.link.pk)

    def test_unpaid_refund_and_renewal(self):
        with patch.dict("os.environ",self.env), patch("billing.square_reconcile.get_record",side_effect=self.records):
            self.assertTrue(self.post().json()["access_changed"])
            self.invoice["status"]="REFUNDED"
            self.assertTrue(self.post("event-2","invoice.refunded","INV").json()["access_changed"])
            self.assertFalse(has_pro_access(self.student))
            self.invoice["status"]="PAID"
            self.sub["charged_through_date"]=(timezone.now().date()+timedelta(days=55)).isoformat()
            self.assertTrue(self.post("event-3","invoice.payment_made","INV").json()["access_changed"])
            self.assertTrue(has_pro_access(self.student))
            self.link.refresh_from_db()
            self.assertGreater(self.link.current_period_end,timezone.now()+timedelta(days=50))
            self.sub["status"]="CANCELED"
            self.assertTrue(self.post("event-4").json()["access_changed"])
            self.assertFalse(has_pro_access(self.student))

    def test_wrong_amount_or_owner_or_expired_is_not_paid(self):
        with patch.dict("os.environ",self.env), patch("billing.square_reconcile.get_record",side_effect=self.records):
            self.invoice["payment_requests"][0]["total_completed_amount_money"]["amount"]=100
            self.post()
            self.assertFalse(has_pro_access(self.student))
            self.invoice["payment_requests"][0]["total_completed_amount_money"]["amount"]=2900
            self.sub["customer_id"]="OTHER"
            self.post("event-2")
            self.assertFalse(has_pro_access(self.student))
            self.sub["customer_id"]="CUS"
            self.sub["charged_through_date"]=(timezone.now().date()-timedelta(days=1)).isoformat()
            self.post("event-3")
            self.assertFalse(has_pro_access(self.student))

    def test_missing_or_newer_unpaid_invoice_never_unlocks(self):
        with patch.dict("os.environ",self.env), patch("billing.square_reconcile.get_record",side_effect=self.records):
            self.sub["invoice_ids"]=[]
            self.post()
            self.assertFalse(has_pro_access(self.student))
            self.sub["invoice_ids"]=["NEW","INV"]
            def records(kind, obj_id):
                if kind=="invoice" and obj_id=="NEW":
                    return dict(self.invoice,id="NEW",status="UNPAID")
                return self.records(kind,obj_id)
            with patch("billing.square_reconcile.get_record",side_effect=records):
                self.post("event-2","invoice.payment_made","INV")
            self.assertFalse(has_pro_access(self.student))

    def test_unlinked_event_never_creates_account_or_subscription(self):
        with patch.dict("os.environ",self.env), patch("billing.square_reconcile.get_record") as get:
            self.assertFalse(self.post(object_id="UNKNOWN").json()["access_changed"])
            get.assert_not_called()
            self.assertEqual(Subscription.objects.count(),1)

    def test_api_failure_rolls_back_and_can_retry(self):
        with patch.dict("os.environ",self.env), patch("billing.square_reconcile.get_record",side_effect=ReconcileError("offline")):
            self.assertEqual(self.post().status_code,503)
            self.assertFalse(PaymentEvent.objects.exists())
            self.assertFalse(has_pro_access(self.student))
        with patch.dict("os.environ",self.env), patch("billing.square_reconcile.get_record",side_effect=self.records):
            self.assertTrue(self.post().json()["access_changed"])

    def test_disabled_never_contacts_square(self):
        with patch.dict("os.environ",dict(self.env,SQUARE_PRO_SYNC_ENABLED="0")), patch("billing.square_reconcile.get_record") as get:
            self.assertFalse(self.post().json()["access_changed"])
            get.assert_not_called()
            self.assertFalse(has_pro_access(self.student))
