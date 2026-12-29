from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from . import square_pilot
from .access import active_subscription
from .models import Plan, SquarePilotCheckout, Subscription


class SquareProductionPilotTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("named-admin@example.com",is_staff=True)
        self.other = User.objects.create_superuser("other-admin","other@example.com","password")
        self.student = User.objects.create_user("student")
        self.plan = Plan.objects.create(code="mensual",name="Pro",price_usd=29)
        self.url = reverse("square_pilot")
        self.env = {"FDLV_AI_PILOT_USERNAME":self.admin.username,
                    "SQUARE_PRO_PILOT_ENABLED":"1","SQUARE_PRO_SYNC_ENABLED":"1",
                    "SQUARE_PRO_ACCESS_TOKEN":"mock-production-token","SQUARE_PRO_LOCATION_ID":"LOC",
                    "SQUARE_PRO_PLAN_VARIATION_ID":"VAR","SQUARE_MERCHANT_ID":"MERCHANT"}
        self.now = timezone.now().date()
        self.client.force_login(self.admin)

    def test_disabled_and_restricted(self):
        with patch.dict("os.environ",dict(self.env,SQUARE_PRO_PILOT_ENABLED="0")), patch("billing.square_pilot.api") as api:
            self.assertContains(self.client.get(self.url),"Piloto deshabilitado")
            self.client.post(self.url,{"action":"start","confirm":"on"})
            api.assert_not_called()
            self.assertFalse(SquarePilotCheckout.objects.exists())
        with patch.dict("os.environ",self.env),patch("billing.square_pilot.api") as api:
            for user in (self.other,self.student):
                self.client.force_login(user)
                self.assertEqual(self.client.get(self.url).status_code,403)
                self.assertEqual(self.client.post(self.url,{"action":"start","confirm":"on"}).status_code,403)
            api.assert_not_called()

    def test_confirmed_link_idempotent_persisted_and_no_charge(self):
        with patch.dict("os.environ",self.env),patch("billing.square_pilot.verify_plan"),patch(
                "billing.square_pilot.api",return_value={"payment_link":{"id":"LINK","order_id":"ORDER","url":"https://square.link/u/mock"}}) as api:
            self.client.post(self.url,{"action":"start"})
            api.assert_not_called()
            self.assertFalse(SquarePilotCheckout.objects.exists())
            for _ in range(2):
                self.assertRedirects(self.client.post(self.url,{"action":"start","confirm":"on"}),self.url)
            api.assert_called_once()
            method,path,payload=api.call_args.args
            self.assertEqual((method,path),("POST","/v2/online-checkout/payment-links"))
            self.assertEqual(payload["quick_pay"]["price_money"],{"amount":2900,"currency":"USD"})
            self.assertEqual(payload["checkout_options"]["subscription_plan_id"],"VAR")
            self.assertFalse(Subscription.objects.exists())
            self.assertContains(self.client.get(self.url),"https://square.link/u/mock")
            self.assertEqual(SquarePilotCheckout.objects.count(),1)

    def test_attempt_survives_failure_reuses_key(self):
        with patch.dict("os.environ",self.env),patch("billing.square_pilot.verify_plan"),patch(
                "billing.square_pilot.api",side_effect=[square_pilot.PilotError("timeout"),
                {"payment_link":{"id":"LINK","order_id":"ORDER","url":"https://square.link/u/mock"}}]) as api:
            with self.assertRaises(square_pilot.PilotError):
                square_pilot.start(self.admin)
            self.assertEqual(SquarePilotCheckout.objects.count(),1)
            square_pilot.start(self.admin)
            self.assertEqual(api.call_args_list[0].args[2]["idempotency_key"],api.call_args_list[1].args[2]["idempotency_key"])

    def test_reject_wrong_checkout_url(self):
        for url in ["https://sandbox.square.link/u/mock","https://square.link.evil.example/u/mock",
                    "https://evil.example@ square.link/u/mock","http://square.link/u/mock"]:
            self.assertFalse(square_pilot.safe_url(url))

    def test_validate_plan_location_and_price(self):
        loc={"id":"LOC","status":"ACTIVE","currency":"USD","merchant_id":"MERCHANT"}
        phase={"cadence":"MONTHLY","pricing":{"type":"STATIC","price":{"amount":2900,"currency":"USD"}}}
        plan={"id":"VAR","type":"SUBSCRIPTION_PLAN_VARIATION","subscription_plan_variation_data":{"phases":[phase]}}
        with patch.dict("os.environ",self.env),patch("billing.square_pilot.record",side_effect=[loc,plan]):
            square_pilot.verify_plan("LOC","VAR")
        with patch.dict("os.environ",self.env),patch("billing.square_pilot.record",side_effect=[dict(loc,merchant_id="OTHER")]):
            with self.assertRaises(square_pilot.PilotError):
                square_pilot.verify_plan("LOC","VAR")
        phase["cadence"]="WEEKLY"
        with patch.dict("os.environ",self.env),patch("billing.square_pilot.record",side_effect=[loc,plan]):
            with self.assertRaises(square_pilot.PilotError):
                square_pilot.verify_plan("LOC","VAR")

    def attempt(self):
        return SquarePilotCheckout.objects.create(user=self.admin,location_id="LOC",variation_id="VAR",
                        order_id="ORDER",link_id="LINK",checkout_url="https://square.link/u/mock")

    def sub(self):
        return {"id":"SUB","location_id":"LOC","plan_variation_id":"VAR","customer_id":"CUS",
                "status":"ACTIVE","card_id":"CARD","invoice_ids":["INV"],"timezone":"UTC",
                "start_date":self.now.isoformat(),"charged_through_date":(self.now+timedelta(days=29)).isoformat()}

    def invoice(self, order_id="ORDER"):
        return {"id":"INV","subscription_id":"SUB","order_id":order_id,"location_id":"LOC",
                "primary_recipient":{"customer_id":"CUS"},"status":"PAID",
                "payment_requests":[{"computed_amount_money":{"amount":2900,"currency":"USD"},
                                     "total_completed_amount_money":{"amount":2900,"currency":"USD"}}]}

    def order(self, order_id="ORDER", paid=True):
        return {"id":order_id,"location_id":"LOC","customer_id":"CUS","total_money":square_pilot.MONEY,
                "tenders":[{"payment_id":"PAY"}] if paid else [],
                "line_items":[{"name":"Ignición HVAC/R Pro · Mensual","quantity":"1","total_money":square_pilot.MONEY}],
                "fulfillments":[{"type":"DIGITAL","uid":"FULFILLMENT"}],"source":{"name":"Ignicion HVACR"}}

    def payment(self, order_id="ORDER"):
        return {"id":"PAY","order_id":order_id,"location_id":"LOC","status":"COMPLETED","customer_id":"CUS",
                "amount_money":square_pilot.MONEY,"total_money":square_pilot.MONEY}

    def test_payment_association_and_verified_access(self):
        attempt=self.attempt()
        sub=self.sub()
        with patch.dict("os.environ",self.env),patch("billing.square_pilot.api",return_value={"subscriptions":[sub]}),patch(
                "billing.square_pilot.record",side_effect=[self.order(),sub,self.invoice(),self.payment()]):
            link=square_pilot.verify(self.admin)
            self.assertEqual(active_subscription(self.admin),link)
            self.assertIsNone(active_subscription(self.student))
            attempt.refresh_from_db()
            self.assertEqual(attempt.subscription_id,link.pk)

    def test_square_invoice_order_copy_confirmed(self):
        attempt=self.attempt()
        sub=self.sub()
        with patch.dict("os.environ",self.env),patch("billing.square_pilot.api",return_value={"subscriptions":[sub]}) as api,patch(
                "billing.square_pilot.record",side_effect=[self.order(paid=False),sub,self.invoice("BILLED"),
                    self.order("BILLED"),self.payment("BILLED")]):
            link=square_pilot.verify(self.admin)
            self.assertEqual(active_subscription(self.admin),link)
            self.assertIsNone(active_subscription(self.student))
            attempt.refresh_from_db()
            self.assertEqual(attempt.subscription_id,link.pk)
            self.assertEqual(api.call_args.args[:2],("POST","/v2/subscriptions/search"))
            api.assert_called_once()

    def test_invoice_order_without_exact_relation_denies(self):
        self.attempt()
        sub=self.sub()
        for changed in (
                {"fulfillments":[{"type":"DIGITAL","uid":"DIFFERENT"}]},
                {"fulfillments":[]},
                {"customer_id":"OTHER"},
                {"location_id":"OTHER"},
                {"total_money":{"amount":2800,"currency":"USD"}},
                {"source":{"name":"OTHER"}},
                {"line_items":[]},
                {"tenders":[{"payment_id":"PAY"},{"payment_id":"OTHER"}]}):
            with self.subTest(changed=changed),patch.dict("os.environ",self.env),patch(
                    "billing.square_pilot.api",return_value={"subscriptions":[sub]}),patch(
                    "billing.square_pilot.record",side_effect=[self.order(paid=False),sub,self.invoice("BILLED"),
                        dict(self.order("BILLED"),**changed)]):
                with self.assertRaises(square_pilot.PilotError):
                    square_pilot.verify(self.admin)
                self.assertFalse(Subscription.objects.exists())

    def test_payment_status_and_customer_check(self):
        attempt=self.attempt()
        order=self.order()
        for changed in ({"status":"FAILED"},{"customer_id":"OTHER"},{"order_id":"OTHER"},
                        {"refunded_money":{"amount":2900,"currency":"USD"}}):
            with self.subTest(changed=changed),patch.dict("os.environ",self.env),patch(
                    "billing.square_pilot.record",return_value=dict(self.payment(),**changed)):
                with self.assertRaises(square_pilot.PilotError):
                    square_pilot.paid_order(attempt,order,"CUS")
        self.assertFalse(Subscription.objects.exists())

    def test_student_checkout_and_ai_are_private_and_require_verified_payment(self):
        from core.assistant_views import student_paid_pilot_allowed
        from django.contrib.auth.models import AnonymousUser
        outsider = User.objects.create_user("outsider")
        env = dict(self.env, SQUARE_PRO_STUDENT_PILOT_USER_ID=str(self.student.pk), FDLV_AI_PRO_ENABLED="0")
        with patch.dict("os.environ",env),patch("billing.square_pilot.verify_plan"),patch(
                "billing.square_pilot.api",return_value={"payment_link":{"id":"STUDENTLINK","order_id":"STUDENTORDER",
                "url":"https://square.link/u/student"}}) as api:
            self.client.force_login(outsider)
            self.assertEqual(self.client.get(self.url).status_code,403)
            self.assertFalse(student_paid_pilot_allowed(outsider))
            self.assertFalse(student_paid_pilot_allowed(AnonymousUser()))
            self.client.force_login(self.student)
            self.assertContains(self.client.get(reverse("memberships")), "Activar Pro")
            self.assertFalse(student_paid_pilot_allowed(self.student))
            self.client.post(self.url,{"action":"start","confirm":"on"})
            self.assertIn("?returned=1",api.call_args.args[2]["checkout_options"]["redirect_url"])
            self.assertFalse(Subscription.objects.exists())
            self.assertContains(self.client.get(self.url+"?returned=1"), 'getElementById("verify-payment").click()')
            self.assertFalse(student_paid_pilot_allowed(self.student))
        sub=self.sub()
        with patch.dict("os.environ",env),patch("billing.square_pilot.api",return_value={"subscriptions":[sub]}),patch(
                "billing.square_pilot.record",side_effect=[self.order("STUDENTORDER",paid=False),sub,
                    self.invoice("BILLED"),self.order("BILLED"),self.payment("BILLED")]):
            link=square_pilot.verify(self.student)
            self.assertTrue(student_paid_pilot_allowed(self.student))
            self.assertFalse(student_paid_pilot_allowed(outsider))
        with patch.dict("os.environ",env),patch("core.assistant_views.ai_available",return_value=True),patch(
                "core.assistant_views.provider_response",return_value="Respuesta IA ficticia") as provider:
            url=reverse("assistant_tool",args=["coach"])
            data={"topic":"team","query":"Caso de prueba","mode":"ai","consent":"on"}
            self.assertEqual(self.client.post(url,data).status_code,302)
            provider.assert_called_once()
            link.status=Subscription.Status.CANCELED
            link.save(update_fields=["status"])
            self.assertEqual(self.client.post(url,data).status_code,200)
            provider.assert_called_once()
            self.client.force_login(outsider)
            self.assertEqual(self.client.post(url,data).status_code,200)
            provider.assert_called_once()

    def test_secure_browser_without_origin_keeps_csrf_protection(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        with patch.dict("os.environ", self.env), patch("billing.square_pilot.start") as start:
            page = client.get(self.url, secure=True)
            self.assertEqual(page["Referrer-Policy"], "same-origin")
            token = client.cookies["csrftoken"].value
            post_data = {"action": "start", "confirm": "on", "csrfmiddlewaretoken": token}
            self.assertEqual(client.post(self.url, post_data, secure=True).status_code, 403)
            self.assertEqual(client.post(self.url, post_data, secure=True,
                                         HTTP_REFERER="https://other.example/").status_code, 403)
            self.assertEqual(client.post(self.url, {"action":"start","confirm":"on"}, secure=True,
                                         HTTP_REFERER="https://testserver"+self.url).status_code, 403)
            start.assert_not_called()
            response = client.post(self.url, post_data, secure=True,
                                   HTTP_REFERER="https://testserver"+self.url)
            self.assertEqual(response.status_code, 302)
            start.assert_called_once()
