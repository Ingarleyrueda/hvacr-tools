from datetime import date, timedelta
from django.contrib.auth.models import User, Permission
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from academy.models import Mundo, MentoringRequest
from academy.booking import SQUARE_PACKAGE_URL, SQUARE_SINGLE_URL
from .models import ProgramAssignment, MembershipInterest, Subscription, PaymentEvent
from .programs import assign_program, current_program, six_month_end


@override_settings(PILOT_ACCESS=False)
class ProgramTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user("one@example.com")
        self.other = User.objects.create_user("two@example.com")
        self.mentor = User.objects.create_user("mentor@example.com", is_staff=True)
        self.mentor.user_permissions.add(*Permission.objects.filter(content_type__app_label="core", codename__in=["view_mentorshipplan", "change_mentorshipplan"]))
        self.mundo = Mundo.objects.create(slug="termostato", name="Termostato", description="Mentalidad")
        self.second = Mundo.objects.create(slug="equipo-delegacion", name="Equipo", description="Equipo")
        self.detail = reverse("academy:detail", args=[self.mundo.slug])
        self.queue = reverse("academy:mentor_requests")
        self.student_page = reverse("mentor_student", args=[self.student.pk])
        self.today = timezone.localdate()
        self.client.force_login(self.student)

    def assignment(self, tier="six_month", starts=None):
        return assign_program(self.student, self.mentor, tier, starts or self.today)

    def test_permission_and_history(self):
        data = {"action":"program","tier":"six_month","starts_on":self.today.isoformat(),"confirmed":"on"}
        self.assertEqual(self.client.post(self.student_page,data).status_code,403)
        self.client.force_login(self.mentor)
        self.assertEqual(self.client.post(self.student_page,dict(data,confirmed="")).status_code,200)
        self.assertFalse(ProgramAssignment.objects.exists())
        self.assertRedirects(self.client.post(self.student_page,data),self.student_page)
        self.assertRedirects(self.client.post(self.student_page,data),self.student_page)
        self.assertEqual(ProgramAssignment.objects.count(),1)
        self.assertRedirects(self.client.post(self.student_page,dict(data,tier="implementation")),self.student_page)
        self.assertEqual(ProgramAssignment.objects.count(),2)
        self.assertEqual(current_program(self.student).tier,"implementation")
        self.assertContains(self.client.get(self.student_page),"Historial de programas")
        self.client.post(self.student_page,{"action":"close_program"})
        self.assertIsNone(current_program(self.student))
        self.assertEqual(ProgramAssignment.objects.count(),2)
        self.assertFalse(Subscription.objects.exists())
        self.assertFalse(PaymentEvent.objects.exists())

    def test_calendar_and_access(self):
        self.assertEqual(six_month_end(date(2026,8,31)),date(2027,2,28))
        self.assertEqual(self.client.get(reverse("quote")).status_code,200)
        self.assertRedirects(self.client.get(reverse("metrics")),reverse("dashboard"))
        self.assignment("single")
        self.assertEqual(self.client.get(reverse("assessment")).status_code,200)
        self.assertEqual(self.client.get(reverse("quote")).status_code,200)
        self.assertRedirects(self.client.get(reverse("metrics")),reverse("dashboard"))
        self.assignment("six_month")
        self.assertEqual(self.client.get(reverse("quote")).status_code,200)
        self.assertEqual(self.client.get(reverse("metrics")).status_code,200)
        self.assignment("six_month", date(2020,1,1))
        self.assertIsNone(current_program(self.student))
        self.assertEqual(self.client.get(reverse("quote")).status_code,200)
        self.assertRedirects(self.client.get(reverse("metrics")),reverse("dashboard"))

    def test_package_link_only_after_approval_and_active(self):
        data={"mode":"package","goal":"Gestionar equipo"}
        self.assertEqual(self.client.post(self.detail,data).status_code,200)
        self.assertFalse(MentoringRequest.objects.exists())
        self.assignment()
        self.assertNotContains(self.client.get(self.detail),SQUARE_SINGLE_URL)
        self.assertRedirects(self.client.post(self.detail,data),self.detail)
        item=MentoringRequest.objects.get()
        self.assertNotContains(self.client.get(self.detail),SQUARE_PACKAGE_URL)
        self.assertEqual(self.client.post(self.queue,{"action":"approve","id":item.pk}).status_code,403)
        self.client.force_login(self.mentor)
        self.assertRedirects(self.client.post(self.queue,{"action":"approve","id":item.pk}),self.queue)
        self.client.force_login(self.student)
        self.assertContains(self.client.get(self.detail),SQUARE_PACKAGE_URL)
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(self.detail),SQUARE_PACKAGE_URL)
        self.assertNotContains(self.client.get(reverse("dashboard")),"Gestionar equipo")
        self.client.force_login(self.mentor)
        self.client.post(self.student_page,{"action":"close_program"})
        self.client.force_login(self.student)
        self.assertNotContains(self.client.get(self.detail),SQUARE_PACKAGE_URL)

    def test_single_session_completion(self):
        self.assignment("single")
        data={"mode":"single","goal":"Definir precio"}
        self.assertRedirects(self.client.post(self.detail,data),self.detail)
        item=MentoringRequest.objects.get()
        self.assertEqual(self.client.post(reverse("academy:detail",args=[self.second.slug]),data).status_code,200)
        self.assertEqual(MentoringRequest.objects.count(),1)
        self.client.force_login(self.mentor)
        self.client.post(self.queue,{"action":"approve","id":item.pk})
        self.client.post(self.queue,{"action":"complete","id":item.pk,"completed_on":(self.today+timedelta(days=1)).isoformat()})
        item.refresh_from_db()
        self.assertEqual(item.status,"approved")
        self.client.post(self.queue,{"action":"complete","id":item.pk,"completed_on":self.today.isoformat(),"session_summary":"Definimos una tarifa"})
        item.refresh_from_db()
        self.assertEqual(item.status,"completed")
        self.client.force_login(self.student)
        self.assertContains(self.client.get(reverse("dashboard")),"Definimos una tarifa")
        self.assertContains(self.client.get(reverse("dashboard")),"Sesión utilizada")
        self.assertNotContains(self.client.get(self.detail),SQUARE_PACKAGE_URL)
        self.assertEqual(self.client.post(self.detail,data).status_code,200)

    def test_interest_does_not_grant_program(self):
        self.client.post(reverse("memberships"),{"action":"interest","tier":"six_month","consent":"on"})
        self.assertTrue(MembershipInterest.objects.exists())
        self.assertIsNone(current_program(self.student))


@override_settings(PILOT_ACCESS=False)
class ProMembershipTests(TestCase):
    def setUp(self):
        from .models import Plan
        self.user = User.objects.create_user("pro-demo@example.com")
        self.mentor = User.objects.create_user("pro-mentor@example.com", is_staff=True)
        self.plan = Plan.objects.create(code="mensual", name="Pro", price_usd=29)
        self.client.force_login(self.user)

    def test_expired_and_canceled_are_not_pro(self):
        from .access import has_pro_access
        now = timezone.now()
        item = Subscription.objects.create(user=self.user, plan=self.plan, provider_subscription_id="test", status="active", current_period_start=now-timedelta(days=2), current_period_end=now-timedelta(days=1))
        self.assertFalse(has_pro_access(self.user))
        item.current_period_end = now+timedelta(days=28)
        item.save()
        self.assertTrue(has_pro_access(self.user))
        item.status = "canceled"
        item.save()
        self.assertFalse(has_pro_access(self.user))
        item.status = "active"
        item.current_period_start = now+timedelta(days=1)
        item.save()
        self.assertFalse(has_pro_access(self.user))
        item.current_period_start = None
        item.save()
        self.assertFalse(has_pro_access(self.user))

    def test_included_in_six_month_program_not_single(self):
        from .access import has_pro_access
        assign_program(self.user, self.mentor, "single", timezone.localdate())
        self.assertFalse(has_pro_access(self.user))
        assign_program(self.user, self.mentor, "six_month", timezone.localdate())
        self.assertTrue(has_pro_access(self.user))
        assign_program(self.user, self.mentor, "implementation", timezone.localdate())
        self.assertTrue(has_pro_access(self.user))

    def test_display_price_no_checkout(self):
        response = self.client.get(reverse("memberships"))
        self.assertContains(response, "$29 USD/mes")
        self.assertContains(response, "La compra y renovación automática aún no están habilitadas")
        self.assertFalse(Subscription.objects.exists())
        self.assertFalse(PaymentEvent.objects.exists())



class SquareWebhookReceiptTests(TestCase):
    def test_signature_merchant_and_replay_without_pro_activation(self):
        import json
        import base64
        import hashlib
        import hmac
        from unittest.mock import patch
        url = "https://ignicionhvacr.com/billing/square/webhook/"
        secret = "test-signature-only"
        endpoint = reverse("square_webhook")
        event = {"event_id":"test-evt", "type":"invoice.payment_made", "merchant_id":"merchant-test", "data":{"id":"invoice-test", "object":{"private":"DO_NOT_STORE"}}}
        def post(payload, sign=True):
            raw = json.dumps(payload).encode()
            sig = base64.b64encode(hmac.new(secret.encode(), url.encode()+raw, hashlib.sha256).digest()).decode()
            return self.client.post(endpoint, raw, content_type="application/json", HTTP_X_SQUARE_HMACSHA256_SIGNATURE=sig if sign else "invalid")
        with patch.dict("os.environ", {"SQUARE_WEBHOOK_SIGNATURE_KEY":secret, "SQUARE_WEBHOOK_NOTIFICATION_URL":url, "SQUARE_MERCHANT_ID":"merchant-test"}):
            self.assertEqual(post(event, False).status_code, 403)
            self.assertEqual(post(dict(event, merchant_id="other")).status_code, 403)
            self.assertFalse(PaymentEvent.objects.exists())
            for _ in range(2):
                self.assertEqual(post(event).json(), {"status":"received", "access_changed":False})
            self.assertEqual(PaymentEvent.objects.count(), 1)
            self.assertNotIn("DO_NOT_STORE", str(PaymentEvent.objects.get().payload))
            self.assertFalse(Subscription.objects.exists())
