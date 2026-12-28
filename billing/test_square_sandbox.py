from unittest.mock import patch
from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse
from .models import Subscription
from . import square_sandbox


class SandboxTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("named-admin@example.com", is_staff=True)
        self.student = User.objects.create_user("student@example.com")
        self.endpoint = reverse("square_sandbox")
        self.env = {"FDLV_AI_PILOT_USERNAME": self.admin.username,
                    "SQUARE_SANDBOX_APPLICATION_ID": "test-id", "SQUARE_SANDBOX_ACCESS_TOKEN": "test-secret",
                    "SQUARE_SANDBOX_LOCATION_ID": "LOC"}

    def test_no_student_access(self):
        with patch.dict("os.environ", self.env), patch("billing.square_sandbox.api") as api:
            self.assertEqual(self.client.get(self.endpoint).status_code, 302)
            self.client.force_login(self.student)
            self.assertEqual(self.client.get(self.endpoint).status_code, 403)
            self.assertEqual(self.client.post(self.endpoint, {"action":"run"}).status_code, 403)
            api.assert_not_called()

    def test_confirm_and_no_pro(self):
        self.client.force_login(self.admin)
        with patch.dict("os.environ", self.env), patch("billing.square_sandbox.location", return_value={"id":"LOC","name":"Test"}), patch(
                "billing.square_sandbox.create_test_subscription", return_value="SUB") as create, patch(
                "billing.square_sandbox.inspect_subscription", return_value={"fully_paid":True,"invoice_state":"PAID","subscription_state":"ACTIVE"}):
            self.assertContains(self.client.get(self.endpoint), "Square Sandbox conectado")
            self.assertEqual(self.client.post(self.endpoint, {"action":"run"}).status_code, 200)
            create.assert_not_called()
            for _ in range(2):
                self.assertRedirects(self.client.post(self.endpoint, {"action":"run","confirm":"on"}), self.endpoint)
            create.assert_called_once()
            self.assertContains(self.client.get(self.endpoint), "Pago simulado de $29 confirmado")
            self.assertFalse(Subscription.objects.exists())

    def test_csrf(self):
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.admin)
        with patch.dict("os.environ", self.env):
            self.assertEqual(c.post(self.endpoint, {"action":"run","confirm":"on"}).status_code, 403)

    def test_card_and_subscription_payload(self):
        responses = [{"id_mappings":[{"client_object_id":"#sandbox-monthly","object_id":"VAR"}]},
                     {"object":{"subscription_plan_variation_data":{"phases":[{"cadence":"MONTHLY","pricing":{"type":"STATIC","price":{"amount":2900,"currency":"USD"}}}]}}},
                     {"customer":{"id":"CUS"}},{"card":{"id":"CARD"}},{"subscription":{"id":"SUB"}}]
        with patch.dict("os.environ", self.env), patch("billing.square_sandbox.api", side_effect=responses) as api:
            self.assertEqual(square_sandbox.create_test_subscription("LOC","a"*32), "SUB")
            self.assertEqual(api.call_args_list[3].args[2]["source_id"], "cnon:card-nonce-ok")
            self.assertEqual(api.call_args_list[4].args[2]["card_id"], "CARD")
            self.assertEqual(api.call_args_list[4].args[2]["plan_variation_id"], "VAR")

    def test_active_not_payment(self):
        with patch("billing.square_sandbox.api", return_value={"subscription":{"id":"SUB","status":"ACTIVE"}}):
            self.assertFalse(square_sandbox.inspect_subscription("SUB")["fully_paid"])
        with patch("billing.square_sandbox.api", side_effect=[{"subscription":{"id":"SUB","invoice_ids":["INV"]}},
                {"invoice":{"subscription_id":"SUB","status":"PAID","payment_requests":[{"total_completed_amount_money":{"amount":2900,"currency":"USD"}}]}}]):
            self.assertTrue(square_sandbox.inspect_subscription("SUB")["fully_paid"])

    def test_deactivation_diagnostic_uses_code_not_private_detail(self):
        responses = [
            {"subscription":{"id":"SUB","status":"DEACTIVATED","charged_through_date":"2026-12-31"}},
            {"subscription_events":[{"subscription_event_type":"DEACTIVATE_SUBSCRIPTION",
                                     "info":{"code":"CUSTOMER_NO_EMAIL","detail":"private customer"}}]},
        ]
        with patch("billing.square_sandbox.api", side_effect=responses) as api:
            result = square_sandbox.inspect_subscription("SUB")
        self.assertEqual(result["deactivation_codes"], ["CUSTOMER_NO_EMAIL"])
        self.assertEqual(result["invoiced_through"], "2026-12-31")
        self.assertFalse(result["fully_paid"])
        self.assertNotIn("private customer", str(result))
        api.assert_called_with("GET", "/v2/subscriptions/SUB/events")

    def test_diagnostic_failure_does_not_hide_subscription(self):
        with patch("billing.square_sandbox.api", side_effect=[
                {"subscription":{"id":"SUB","status":"DEACTIVATED"}},
                square_sandbox.SandboxError("Unavailable")]):
            result = square_sandbox.inspect_subscription("SUB")
        self.assertEqual(result["subscription_state"], "DEACTIVATED")
        self.assertTrue(result["diagnostic_unavailable"])
        self.assertFalse(result["fully_paid"])

    def test_hosted_checkout_private_and_idempotent_for_session(self):
        self.client.force_login(self.admin)
        link={"url":"https://sandbox.square.link/u/test", "order_id":"ORDER", "link_id":"LINK"}
        with patch.dict("os.environ", self.env), patch("billing.square_sandbox.location",return_value={"id":"LOC","name":"Test"}), patch(
                "billing.square_sandbox.create_test_checkout",return_value=link) as create, patch(
                "billing.square_sandbox.inspect_checkout",return_value={"fully_paid":True}):
            for _ in range(2):
                self.assertRedirects(self.client.post(self.endpoint,{"action":"checkout","confirm":"on"}),self.endpoint)
            create.assert_called_once()
            self.assertContains(self.client.get(self.endpoint),"Pago inicial simulado de $29 confirmado")
            self.assertFalse(Subscription.objects.exists())
            self.client.force_login(self.student)
            self.assertEqual(self.client.post(self.endpoint,{"action":"checkout","confirm":"on"}).status_code,403)

    def test_hosted_checkout_payload_and_sandbox_url_only(self):
        with patch.dict("os.environ",self.env), patch("billing.square_sandbox.test_plan_variation",return_value="VAR"), patch(
                "billing.square_sandbox.api",return_value={"payment_link":{"id":"L","order_id":"O","url":"https://sandbox.square.link/u/test"}}) as api:
            result=square_sandbox.create_test_checkout("LOC","a"*32)
            self.assertEqual(result["order_id"],"O")
            payload=api.call_args.args[2]
            self.assertEqual(payload["checkout_options"]["subscription_plan_id"],"VAR")
            self.assertEqual(payload["quick_pay"]["price_money"],{"amount":2900,"currency":"USD"})
            self.assertEqual(api.call_args.args[:2],("POST","/v2/online-checkout/payment-links"))
            for url in ["https://square.link/u/test","https://sandbox.square.link.evil.com/u/test","https://evil.com@ sandbox.square.link/u/test","http://sandbox.square.link/u/test"]:
                api.return_value={"payment_link":{"id":"L","order_id":"O","url":url}}
                with self.assertRaises(square_sandbox.SandboxError):
                    square_sandbox.create_test_checkout("LOC","a"*32)

    def test_checkout_payment_requires_matching_square_record(self):
        order={"id":"O","location_id":"LOC","total_money":{"amount":2900,"currency":"USD"},"tenders":[{"payment_id":"P"}]}
        payment={"id":"P","order_id":"O","location_id":"LOC","status":"COMPLETED",
                 "amount_money":{"amount":2900,"currency":"USD"},"total_money":{"amount":2900,"currency":"USD"}}
        with patch.dict("os.environ",self.env):
            for expected, value in [(True,payment),(False,dict(payment,status="FAILED")),(False,dict(payment,order_id="OTHER")),
                                    (False,dict(payment,refunded_money={"amount":100,"currency":"USD"}))]:
                with patch("billing.square_sandbox.api",side_effect=[{"order":order},{"payment":value}]):
                    self.assertEqual(square_sandbox.inspect_checkout("O","LOC")["fully_paid"],expected)
