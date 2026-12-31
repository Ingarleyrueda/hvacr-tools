from datetime import timedelta
import base64
import hashlib
import hmac
import json
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.legal import LEGAL_VERSION
from . import square_pilot
from .access import active_subscription
from .models import PaymentEvent, Plan, SquarePilotCheckout, Subscription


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
            self.assertContains(self.client.get(self.url+"?returned=1"), 'getElementById("auto-verify-form").requestSubmit()')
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

    def test_student_return_retries_are_bounded_and_never_create_another_checkout(self):
        self.client.force_login(self.student)
        SquarePilotCheckout.objects.create(user=self.student,location_id="LOC",variation_id="VAR",
                        order_id="ORDER",link_id="LINK",checkout_url="https://square.link/u/mock")
        env=dict(self.env,SQUARE_PRO_STUDENT_PILOT_USER_ID=str(self.student.pk))
        with patch.dict("os.environ",env),patch("billing.square_pilot.start") as start,patch(
                "billing.square_pilot.verify",side_effect=square_pilot.PilotError("Factura pendiente")) as verify:
            page=self.client.get(self.url+"?returned=1")
            self.assertContains(page,"Estamos confirmando tu pago")
            self.assertNotContains(page,"https://square.link/u/mock")
            for i in range(6):
                response=self.client.post(self.url,{"action":"verify","auto_retry":str(i)})
                dest=self.url+(f"?returned=1&retry={i+1}" if i<5 else "?pending=1")
                self.assertRedirects(response,dest)
            self.assertNotContains(self.client.get(self.url+"?pending=1"),"auto-verify-form")
            self.assertNotContains(self.client.get(self.url+"?pending=1"),"https://square.link/u/mock")
            self.assertRedirects(self.client.post(self.url,{"action":"verify","auto_retry":"6"}),self.url)
            start.assert_not_called()
            self.assertEqual(verify.call_count,7)
            self.assertFalse(Subscription.objects.exists())

    def test_signed_paid_invoice_links_only_matching_pending_student_checkout(self):
        attempt=SquarePilotCheckout.objects.create(user=self.student,location_id="LOC",variation_id="VAR",
                order_id="ORDER",link_id="LINK",checkout_url="https://square.link/u/mock")
        env=dict(self.env,SQUARE_PRO_STUDENT_PILOT_USER_ID=str(self.student.pk),
                 SQUARE_WEBHOOK_SIGNATURE_KEY="secret",SQUARE_WEBHOOK_NOTIFICATION_URL="https://ignicionhvacr.com/billing/square/webhook/")
        sub=self.sub()
        invoice=self.invoice("BILLED")
        checkout=self.order(paid=False)
        def post(event_id, good=True):
            raw=json.dumps({"event_id":event_id,"type":"invoice.payment_made","merchant_id":"MERCHANT",
                            "data":{"id":"INV"}}).encode()
            sig=base64.b64encode(hmac.new(b"secret",env["SQUARE_WEBHOOK_NOTIFICATION_URL"].encode()+raw,hashlib.sha256).digest()).decode()
            return self.client.post(reverse("square_webhook"),raw,content_type="application/json",
                                    HTTP_X_SQUARE_HMACSHA256_SIGNATURE=sig if good else "bad")
        with patch.dict("os.environ",env),patch("billing.square_reconcile.get_record",return_value=invoice),patch(
                "billing.square_pilot.api",return_value={"subscriptions":[sub]}) as api:
            with patch("billing.square_pilot.record") as record:
                self.assertEqual(post("invalid",False).status_code,403)
                record.assert_not_called()
            with patch("billing.square_pilot.record",side_effect=[invoice,checkout,
                    dict(self.order("BILLED"),fulfillments=[{"type":"DIGITAL","uid":"OTHER"}])]):
                self.assertFalse(post("unrelated").json()["access_changed"])
            self.assertFalse(Subscription.objects.exists())
            with patch("billing.square_pilot.record",side_effect=[invoice,checkout,self.order("BILLED"),
                    checkout,sub,invoice,self.order("BILLED"),dict(self.payment("BILLED"),status="PENDING")]):
                self.assertEqual(post("paid").status_code,503)
            self.assertFalse(PaymentEvent.objects.filter(event_id="paid").exists())
            self.assertFalse(Subscription.objects.exists())
            with patch("billing.square_pilot.record",side_effect=[invoice,checkout,self.order("BILLED"),
                    checkout,sub,invoice,self.order("BILLED"),self.payment("BILLED")]):
                self.assertTrue(post("paid").json()["access_changed"])
            attempt.refresh_from_db()
            self.assertEqual(active_subscription(self.student),attempt.subscription)
            self.assertIsNone(active_subscription(self.admin))
            self.assertFalse(post("paid").json()["access_changed"])
            self.assertEqual(PaymentEvent.objects.get(event_id="paid").subscription_id,attempt.subscription_id)
            self.assertEqual(Subscription.objects.count(),1)
            for call in api.call_args_list:
                self.assertEqual(call.args[:2],("POST","/v2/subscriptions/search"))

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

    def test_prior_subscription_cannot_start_another_checkout(self):
        env = dict(self.env, SQUARE_PRO_STUDENT_PILOT_USER_ID=str(self.student.pk))
        Subscription.objects.create(user=self.student, plan=self.plan, provider="square",
                                    provider_subscription_id="OLD", status="canceled")
        self.client.force_login(self.student)
        with patch.dict("os.environ", env), patch("billing.square_pilot.api") as api:
            self.assertContains(self.client.get(reverse("memberships")), "Consultar mi suscripción")
            self.assertNotContains(self.client.get(self.url), "Crear único enlace privado")
            self.client.post(self.url, {"action":"start", "confirm":"on"})
            api.assert_not_called()
            self.assertFalse(SquarePilotCheckout.objects.exists())

    def test_public_checkout_remains_closed(self):
        outsider = User.objects.create_user("free-public")
        env = dict(self.env, SQUARE_PRO_STUDENT_PILOT_USER_ID=str(self.student.pk))
        with patch.dict("os.environ", env), patch("billing.square_pilot.api") as api:
            self.client.logout()
            for route in ("home", "memberships"):
                response = self.client.get(reverse(route))
                self.assertNotContains(response, "Prototipo")
                self.assertNotContains(response, "Modo piloto")
                self.assertNotContains(response, self.url)
            self.client.force_login(outsider)
            response = self.client.get(reverse("memberships"))
            self.assertNotContains(response, "Activar Pro")
            self.assertContains(response, "La compra y renovación automática aún no están habilitadas")
            self.assertEqual(self.client.post(self.url, {"action":"start", "confirm":"on"}).status_code, 403)
            for route in ("assessment", "quote"):
                self.assertEqual(self.client.get(reverse(route)).status_code, 200)
            api.assert_not_called()

    def public_env(self, **extra):
        return dict(self.env, SQUARE_PRO_PUBLIC_ENABLED="1", SQUARE_PRO_PUBLIC_CHECKOUT_CAP="1",
                    SQUARE_PRO_PUBLIC_TERMS_VERSION=LEGAL_VERSION, IGNICION_LEGAL_APPROVED_VERSION=LEGAL_VERSION,
                    SQUARE_PRO_SELF_CANCEL_ENABLED="1", SQUARE_WEBHOOK_SIGNATURE_KEY="secret",
                    SQUARE_WEBHOOK_NOTIFICATION_URL="https://ignicionhvacr.com/billing/square/webhook/", **extra)

    def public_attempt(self, user=None):
        return SquarePilotCheckout.objects.create(user=user or self.student, location_id="LOC", variation_id="VAR",
            order_id="ORDER", link_id="LINK", checkout_url="https://square.link/u/mock",
            commercial_consent_at=timezone.now(), commercial_terms_version=LEGAL_VERSION)

    def test_commercial_checkout_off_by_default_and_consent_capacity_idempotency(self):
        from . import public_checkout
        url = reverse("square_checkout")
        self.client.force_login(self.student)
        data = {"action":"start","confirm":"on","terms_version":LEGAL_VERSION}
        with patch.dict("os.environ",dict(self.env,SQUARE_PRO_PUBLIC_ENABLED="0")),patch("billing.square_pilot.api") as api:
            self.assertEqual(self.client.post(url,data).status_code,403)
            api.assert_not_called()
        with patch.dict("os.environ",self.public_env()),patch("accounts.recovery.ready",return_value=True),patch("core.assistant.ai_available",return_value=True),patch(
                "core.assistant.commercial_ai_limits",return_value=(100,10)),patch("billing.square_pilot.verify_plan"),patch(
                "billing.square_pilot.api",return_value={"payment_link":{"id":"L","order_id":"ORDER","url":"https://square.link/u/mock"}}) as api:
            self.assertContains(self.client.get(reverse("memberships")),"Suscribirme")
            self.assertContains(self.client.get(url),"renovación automática")
            self.client.post(url,dict(data,confirm=""))
            self.client.post(url,dict(data,terms_version="old"))
            api.assert_not_called()
            self.client.post(url,data)
            self.client.post(url,data)
            api.assert_called_once()
            attempt=SquarePilotCheckout.objects.get(user=self.student)
            self.assertEqual(attempt.commercial_terms_version,LEGAL_VERSION)
            self.assertEqual(api.call_args.args[2]["payment_note"],public_checkout.note(attempt))
            self.assertEqual(api.call_args.args[2]["checkout_options"]["redirect_url"],
                             "https://ignicionhvacr.com/billing/square/checkout/?returned=1")
            self.assertFalse(Subscription.objects.exists())
            self.assertContains(self.client.get(url+"?returned=1"),"commercial-verify")
            self.assertNotContains(self.client.get(url+"?returned=1"),"https://square.link/u/mock")
            other=User.objects.create_user("another-public")
            self.client.force_login(other)
            self.client.post(url,data)
            api.assert_called_once()
            self.assertFalse(SquarePilotCheckout.objects.filter(user=other).exists())

    def test_guest_can_discover_public_membership_but_cannot_reserve_without_login(self):
        self.client.logout()
        with patch.dict("os.environ", self.public_env()), patch("accounts.recovery.ready", return_value=True), patch(
                "core.assistant.ai_available", return_value=True), patch(
                "core.assistant.commercial_ai_limits", return_value=(100,10)), patch("billing.square_pilot.api") as api:
            response = self.client.get(reverse("memberships"))
            self.assertContains(response, "Crear cuenta para suscribirme")
            self.assertContains(response, "Entrar para suscribirme")
            self.assertNotContains(response, "La compra y renovación automática aún no están habilitadas")
            self.assertEqual(self.client.post(reverse("square_checkout"), {"action":"start"}).status_code, 302)
            self.assertFalse(SquarePilotCheckout.objects.exists())
            self.public_attempt()
            self.assertNotContains(self.client.get(reverse("memberships")), "Crear cuenta para suscribirme")
            api.assert_not_called()

    def test_public_verification_after_sales_paused_never_exposes_another_account(self):
        from . import public_checkout
        self.public_attempt()
        other=User.objects.create_user("unrelated-public")
        with patch.dict("os.environ",dict(self.env,SQUARE_PRO_PUBLIC_ENABLED="0")),patch(
                "billing.square_pilot.api",return_value={"subscriptions":[self.sub()]}),patch(
                "billing.square_pilot.record",side_effect=[self.order(),self.sub(),self.invoice(),self.payment()]):
            self.client.force_login(other)
            self.assertEqual(self.client.get(reverse("square_checkout")).status_code,403)
            self.client.force_login(self.student)
            self.assertContains(self.client.get(reverse("square_checkout")),"Consultar estado")
            self.client.post(reverse("square_checkout"),{"action":"verify"})
            self.assertIsNotNone(active_subscription(self.student))
            self.assertIsNone(active_subscription(other))
            self.assertTrue(public_checkout.existing_user(self.student))
            self.assertNotContains(self.client.get(reverse("square_checkout")),"https://square.link/u/mock")

    def test_public_webhook_note_is_lookup_hint_not_payment_proof(self):
        from . import public_checkout
        attempt=self.public_attempt()
        env=self.public_env()
        invoice=self.invoice("BILLED")
        checkout=self.order(paid=False)
        billed=self.order("BILLED")
        payment=dict(self.payment("BILLED"),note=public_checkout.note(attempt))
        def send(event_id, signature=True):
            body=json.dumps({"event_id":event_id,"type":"invoice.payment_made","merchant_id":"MERCHANT",
                "data":{"id":"INV"}}).encode()
            sig=base64.b64encode(hmac.new(b"secret",env["SQUARE_WEBHOOK_NOTIFICATION_URL"].encode()+body,hashlib.sha256).digest()).decode()
            return self.client.post(reverse("square_webhook"),body,content_type="application/json",
                HTTP_X_SQUARE_HMACSHA256_SIGNATURE=sig if signature else "invalid")
        with patch.dict("os.environ",env),patch("billing.square_reconcile.get_record",return_value=invoice),patch(
                "billing.square_pilot.api",return_value={"subscriptions":[self.sub()]}):
            with patch("billing.square_pilot.record") as record:
                self.assertEqual(send("invalid",False).status_code,403)
                record.assert_not_called()
            with patch("billing.square_pilot.record",side_effect=[invoice,billed,dict(payment,note="unrelated")]):
                self.assertFalse(send("no-hint").json()["access_changed"])
            self.assertFalse(Subscription.objects.exists())
            bad=dict(billed,fulfillments=[{"type":"DIGITAL","uid":"DIFFERENT"}])
            with patch("billing.square_pilot.record",side_effect=[invoice,billed,payment,checkout,self.sub(),invoice,bad]):
                self.assertEqual(send("mismatch").status_code,503)
            self.assertFalse(Subscription.objects.exists())
            with patch("billing.square_pilot.record",side_effect=[invoice,billed,payment,checkout,self.sub(),invoice,billed,payment]):
                self.assertTrue(send("paid").json()["access_changed"])
            self.assertIsNotNone(active_subscription(self.student))
            self.assertIsNone(active_subscription(self.admin))
            self.assertFalse(send("paid").json()["access_changed"])
            self.assertEqual(Subscription.objects.count(),1)

    def test_public_capacity_requires_ai_and_signed_webhook(self):
        from . import public_checkout
        cases = [
            {"SQUARE_PRO_PUBLIC_CHECKOUT_CAP":"2"}, # budget supports one
            {"SQUARE_WEBHOOK_SIGNATURE_KEY":""},
            {"SQUARE_PRO_PUBLIC_TERMS_VERSION":""},
            {"SQUARE_PRO_PUBLIC_ENABLED":"0"},
            {"IGNICION_LEGAL_APPROVED_VERSION":""},
            {"SQUARE_PRO_SELF_CANCEL_ENABLED":"0"},
        ]
        with patch("accounts.recovery.ready",return_value=True),patch("core.assistant.ai_available",return_value=True),patch(
                "core.assistant.commercial_ai_limits",return_value=(100,10)):
            for overrides in cases:
                with patch.dict("os.environ",dict(self.public_env(),**overrides)):
                    self.assertEqual(public_checkout.capacity(),0)
            with patch.dict("os.environ",self.public_env()):
                self.assertEqual(public_checkout.capacity(),1)

    def test_pending_reconciliation_without_note_or_browser_return(self):
        from django.core.management import call_command
        from io import StringIO
        self.public_attempt()
        with patch.dict("os.environ",dict(self.env,SQUARE_PRO_PUBLIC_ENABLED="0")),patch(
                "billing.square_pilot.api",return_value={"subscriptions":[self.sub()]}) as api,patch(
                "billing.square_pilot.record",side_effect=[self.order(),self.sub(),self.invoice(),self.payment()]):
            output=StringIO()
            call_command("reconcile_pending_pro",stdout=output)
            self.assertIn("verified: 1",output.getvalue())
            self.assertEqual(api.call_args.args[:2],("POST","/v2/subscriptions/search"))
            self.assertIsNotNone(active_subscription(self.student))
            api.reset_mock()
            call_command("reconcile_pending_pro",stdout=StringIO())
            api.assert_not_called()

    def verified_cancel_link(self):
        attempt = self.public_attempt()
        now = timezone.now()
        link = Subscription.objects.create(user=self.student, plan=self.plan, provider="square",
            provider_subscription_id="SUB", provider_customer_id="CUS", status="active",
            current_period_start=now-timedelta(days=1), current_period_end=now+timedelta(days=28))
        attempt.subscription=link
        attempt.verified_at=now
        attempt.save()
        return link

    def test_self_cancel_scoped_confirmed_scheduled_and_idempotent(self):
        link=self.verified_cancel_link()
        url=reverse("manage_subscription")
        other=User.objects.create_user("cancellation-outsider")
        effective=(self.now+timedelta(days=28)).isoformat()
        scheduled=dict(self.sub(),canceled_date=effective)
        with patch.dict("os.environ",dict(self.env,SQUARE_PRO_SELF_CANCEL_ENABLED="1")),patch(
            "billing.square_pilot.record",side_effect=[self.sub(),scheduled]) as read,patch(
            "billing.square_pilot.api",return_value={"subscription":scheduled}) as api:
            self.client.force_login(other)
            self.client.post(url,{"action":"cancel","confirm":"on","subscription_id":"SUB"})
            api.assert_not_called()
            read.assert_not_called()
            self.client.force_login(self.student)
            self.assertContains(self.client.get(url),"Cancelar mi renovación")
            self.client.post(url,{"action":"cancel"})
            api.assert_not_called()
            self.client.post(url,{"action":"cancel","confirm":"on"})
            api.assert_called_once_with("POST","/v2/subscriptions/SUB/cancel")
            link.refresh_from_db()
            self.assertEqual(link.cancel_effective_on.isoformat(),effective)
            self.assertIsNotNone(active_subscription(self.student))
            self.client.post(url,{"action":"cancel","confirm":"on"})
            api.assert_called_once()
            self.assertContains(self.client.get(url),"Square confirmó el fin de la renovación")

    def test_self_cancel_timeout_is_pending_no_repeat_post(self):
        link=self.verified_cancel_link()
        self.client.force_login(self.student)
        url=reverse("manage_subscription")
        with patch.dict("os.environ",dict(self.env,SQUARE_PRO_SELF_CANCEL_ENABLED="1")),patch(
            "billing.square_pilot.record",return_value=self.sub()),patch(
            "billing.square_pilot.api",side_effect=square_pilot.PilotError("timeout")) as api:
            for _ in range(2):
                self.client.post(url,{"action":"cancel","confirm":"on"})
            api.assert_called_once()
            link.refresh_from_db()
            self.assertIsNotNone(link.cancel_requested_at)
            self.assertIsNone(link.cancel_effective_on)
            self.assertContains(self.client.get(url),"falta confirmación de Square")

    def test_self_cancel_wrong_customer_never_posts(self):
        self.verified_cancel_link()
        self.client.force_login(self.student)
        with patch.dict("os.environ",dict(self.env,SQUARE_PRO_SELF_CANCEL_ENABLED="1")),patch(
            "billing.square_pilot.record",return_value=dict(self.sub(),customer_id="OTHER")),patch(
            "billing.square_pilot.api") as api:
            self.client.post(reverse("manage_subscription"),{"action":"cancel","confirm":"on"})
            api.assert_not_called()

    def test_self_cancel_disabled_does_not_contact_square(self):
        self.verified_cancel_link()
        self.client.force_login(self.student)
        with patch.dict("os.environ",dict(self.env,SQUARE_PRO_SELF_CANCEL_ENABLED="0")),patch(
            "billing.square_pilot.api") as api,patch("billing.square_pilot.record") as read:
            self.client.post(reverse("manage_subscription"),{"action":"cancel","confirm":"on"})
            read.assert_not_called()
            api.assert_not_called()

    def test_cancel_pending_refresh_confirms_without_another_post(self):
        link=self.verified_cancel_link()
        link.cancel_requested_at=timezone.now()
        link.save(update_fields=["cancel_requested_at"])
        self.client.force_login(self.student)
        scheduled=dict(self.sub(),canceled_date=(self.now+timedelta(days=28)).isoformat())
        with patch.dict("os.environ",dict(self.env,SQUARE_PRO_SELF_CANCEL_ENABLED="1")),patch(
            "billing.square_pilot.record",return_value=scheduled) as read,patch("billing.square_pilot.api") as api:
            for _ in range(2):
                self.client.post(reverse("manage_subscription"),{"action":"refresh"})
            read.assert_called_once()
            api.assert_not_called()
            link.refresh_from_db()
            self.assertIsNotNone(link.cancel_effective_on)
