from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import BusinessAssessment, BusinessQuote, MonthlyBusinessMetrics


@override_settings(PILOT_ACCESS=True)
class BusinessWorkspaceTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user("student@example.com", password="testing-only")
        self.other = User.objects.create_user("other@example.com", password="testing-only")
        self.client.force_login(self.student)
        self.assessment = dict(entrepreneur="Estudiante", company="Empresa", mindset=8, technical=9, sales=6, marketing=4, operations=5, team=3, commitment="Definir costos")
        self.quote = dict(title="Servicio", materials="1500", hours="8", hourly_cost="85", other_costs="200", margin="30")
        self.metrics = dict(month=timezone.localdate().strftime("%Y-%m"), revenue="24500", expenses="18375", field_hours="32", jobs_total="10", jobs_delegated="4")

    def test_public_home_and_authenticated_pages(self):
        self.assertContains(self.client.get(reverse("home")), "FUERA DE LA VAN")
        for name in ("dashboard", "assessment", "quote", "metrics"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        self.client.logout()
        for name in ("dashboard", "assessment", "quote", "metrics"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 302)

    def test_save_assessment_and_average(self):
        self.assertRedirects(self.client.post(reverse("assessment"), self.assessment), reverse("assessment"))
        item = BusinessAssessment.objects.get(user=self.student)
        self.assertEqual(item.average, Decimal("5.8"))
        self.assertEqual(item.status, "En transición")
        self.assertEqual(item.priorities[0], (3, "Construcción de equipo"))
        self.assertContains(self.client.get(reverse("dashboard")), "Construcción de equipo")

    def test_invalid_score(self):
        self.client.post(reverse("assessment"), self.assessment | {"team": 11})
        self.assertEqual(BusinessAssessment.objects.count(), 0)

    def test_assessment_thresholds(self):
        for score, expected in [(0, "Crítico"), (4, "En transición"), (7, "Consolidación"), (10, "Consolidación")]:
            item = BusinessAssessment(**(self.assessment | {key: score for key in ("mindset", "technical", "sales", "marketing", "operations", "team")}))
            self.assertEqual(item.status, expected)

    def test_quote_margin_and_rounding(self):
        self.assertRedirects(self.client.post(reverse("quote"), self.quote), reverse("quote"))
        item = BusinessQuote.objects.get(user=self.student)
        self.assertEqual(item.total_cost, Decimal("2380.00"))
        self.assertEqual(item.price, Decimal("3400.00"))
        self.assertEqual(item.profit, Decimal("1020.00"))
        self.client.post(reverse("quote"), self.quote | {"materials": "1", "hours": "0", "other_costs": "0", "margin": "30"})
        self.assertEqual(BusinessQuote.objects.first().price, Decimal("1.43"))

    def test_quote_invalid(self):
        for update in ({"margin": "100"}, {"materials": "-1"}, {"hourly_cost": "NaN"}, {"hours": "0", "materials": "0", "other_costs": "0"}):
            self.client.post(reverse("quote"), self.quote | update)
        self.assertEqual(BusinessQuote.objects.count(), 0)

    def test_metrics_update_and_calculate(self):
        self.assertRedirects(self.client.post(reverse("metrics"), self.metrics), reverse("dashboard"))
        item = MonthlyBusinessMetrics.objects.get(user=self.student)
        self.assertEqual(item.net_profit, Decimal("6125"))
        self.assertEqual(item.net_margin, Decimal("25.0"))
        self.assertEqual(item.delegation_rate, 40)
        self.client.post(reverse("metrics"), self.metrics | {"revenue": "25000"})
        self.assertEqual(MonthlyBusinessMetrics.objects.count(), 1)
        item.refresh_from_db()
        self.assertEqual(item.revenue, Decimal("25000"))

    def test_invalid_delegation(self):
        self.client.post(reverse("metrics"), self.metrics | {"jobs_delegated": "11"})
        self.assertEqual(MonthlyBusinessMetrics.objects.count(), 0)

    def test_history_isolation(self):
        self.client.post(reverse("assessment"), self.assessment | {"company": "PRIVATE_COMPANY"})
        self.client.post(reverse("quote"), self.quote | {"title": "PRIVATE_QUOTE"})
        self.client.post(reverse("metrics"), self.metrics)
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse("assessment")), "PRIVATE_COMPANY")
        self.assertNotContains(self.client.get(reverse("quote")), "PRIVATE_QUOTE")
        self.assertNotContains(self.client.get(reverse("dashboard")), "24.500")

    @override_settings(PILOT_ACCESS=False)
    def test_free_user_can_save_assessment_and_quote(self):
        self.assertRedirects(self.client.post(reverse("assessment"), self.assessment), reverse("assessment"))
        self.assertEqual(BusinessAssessment.objects.count(), 1)
        self.assertRedirects(self.client.post(reverse("quote"), self.quote), reverse("quote"))
        self.assertEqual(BusinessQuote.objects.count(), 1)
        self.assertRedirects(self.client.get(reverse("metrics")), reverse("dashboard"))

    def test_public_signup_cannot_choose_admin(self):
        self.client.logout()
        self.assertNotContains(self.client.get(reverse("signup")), 'value="admin"')
        self.client.post(reverse("signup"), {"username": "admin-try@example.com", "password1": "long-test-password", "password2": "long-test-password", "user_type": "admin"})
        self.assertFalse(User.objects.filter(username="admin-try@example.com").exists())


from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.core.management.base import CommandError
from .models import MentorshipPlan, MentorshipTask, MentorFeedback


@override_settings(PILOT_ACCESS=True)
class MentorshipTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user("student@example.com", password="testing-only")
        self.other = User.objects.create_user("other@example.com", password="testing-only")
        self.mentor = User.objects.create_user("mentor@example.com", password="testing-only", is_staff=True)
        self.mentor.user_permissions.add(*Permission.objects.filter(content_type__app_label="core", codename__in=["view_mentorshipplan", "change_mentorshipplan"]))
        self.client.force_login(self.student)

    def create_plan(self):
        self.assertRedirects(self.client.post(reverse("mentorship_plan"), {"goal": "Delegar diez horas"}), reverse("mentorship_plan"))
        return MentorshipPlan.objects.get(user=self.student)

    def test_plan_is_personalized_and_idempotent(self):
        BusinessAssessment.objects.create(user=self.student, entrepreneur="Alumno", company="Example", mindset=9, technical=8, sales=7, marketing=6, operations=2, team=1, commitment="Revisar costos")
        self.assertContains(self.client.get(reverse("mentorship_plan")), "Construcción de equipo")
        plan = self.create_plan()
        self.assertEqual(plan.tasks.count(), 14)
        self.assertIn("Delegar", plan.tasks.get(week=2).title)
        self.assertIn("costos", plan.tasks.get(week=3).title)
        self.assertEqual(plan.end_date - plan.start_date, timedelta(days=89))
        self.assertEqual(plan.tasks.get(week=13).due_date, plan.end_date)
        self.client.post(reverse("mentorship_plan"), {"goal": "Nueva meta"})
        self.assertEqual(MentorshipPlan.objects.count(), 1)
        self.assertEqual(plan.tasks.count(), 14)
        self.assertContains(self.client.get(reverse("dashboard")), "Nueva meta")

    def test_commitment_completion_and_validation(self):
        plan = self.create_plan()
        self.assertEqual(plan.progress, 0)
        task = plan.tasks.first()
        endpoint = reverse("update_commitment", args=[task.pk])
        self.assertEqual(self.client.get(endpoint).status_code, 405)
        self.assertRedirects(self.client.post(endpoint, {"state": "complete"}), reverse("mentorship_plan"))
        task.refresh_from_db()
        self.assertIsNotNone(task.completed_at)
        self.assertEqual(plan.progress, 8)
        self.client.post(endpoint, {"state": "reopen"})
        self.assertEqual(plan.progress, 0)
        self.client.post(reverse("add_commitment"), {"title": "Inválida", "week": 14})
        self.assertEqual(plan.tasks.count(), 13)
        self.assertRedirects(self.client.post(reverse("add_commitment"), {"title": "Llamar clientes", "week": 2}), reverse("mentorship_plan"))
        self.assertTrue(plan.tasks.filter(title="Llamar clientes", source="student").exists())

    def test_isolation_and_permission_checks(self):
        plan = self.create_plan()
        task = plan.tasks.first()
        self.assertEqual(self.client.get(reverse("mentor_dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("mentor_student", args=[self.other.pk])).status_code, 403)
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse("mentorship_plan")), "Delegar diez horas")
        self.assertEqual(self.client.post(reverse("update_commitment", args=[task.pk]), {"state": "complete"}).status_code, 404)
        self.assertEqual(self.client.post(reverse("add_commitment"), {"title": "Intruso", "week": 1}).status_code, 404)
        self.client.force_login(User.objects.create_user("staff@example.com", is_staff=True))
        self.assertEqual(self.client.get(reverse("mentor_dashboard")).status_code, 403)

    def test_mentor_assignment_feedback_and_search(self):
        plan = self.create_plan()
        self.client.force_login(self.mentor)
        self.assertContains(self.client.get(reverse("mentor_dashboard"), {"q": "student"}), "student@example.com")
        self.assertNotContains(self.client.get(reverse("mentor_dashboard"), {"q": "student"}), "other@example.com")
        endpoint = reverse("mentor_student", args=[self.student.pk])
        self.assertContains(self.client.get(endpoint), "Delegar diez horas")
        self.assertRedirects(self.client.post(endpoint, {"action":"assign", "title":"Definir tarifa", "description":"Costos reales", "week":3}), endpoint)
        self.assertRedirects(self.client.post(endpoint, {"action":"feedback", "message":"Excelente avance"}), endpoint)
        self.assertTrue(plan.tasks.filter(source="mentor", title="Definir tarifa").exists())
        self.assertEqual(MentorFeedback.objects.get().author, self.mentor)
        self.client.force_login(self.student)
        self.assertContains(self.client.get(reverse("mentorship_plan")), "Excelente avance")

    def test_overdue_and_comparison(self):
        plan = self.create_plan()
        plan.start_date = timezone.localdate() - timedelta(days=15)
        plan.save()
        self.assertTrue(plan.tasks.first().overdue)
        self.assertEqual(plan.current_week, 3)
        MonthlyBusinessMetrics.objects.create(user=self.student, month="2026-09-01", revenue=10000, expenses=7000, field_hours=40, jobs_total=20, jobs_delegated=5)
        MonthlyBusinessMetrics.objects.create(user=self.student, month="2026-10-01", revenue=15000, expenses=10000, field_hours=30, jobs_total=25, jobs_delegated=15)
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "Evolución empresarial")
        self.assertContains(response, "Ticket promedio estimado")
        self.assertEqual(response.context["comparison"][0]["delta"], Decimal("5000"))

    def test_provision_mentor_never_elevates_student(self):
        with patch.dict("os.environ", {"MENTOR_BOOTSTRAP_EMAIL": "student@example.com", "MENTOR_BOOTSTRAP_PASSWORD": "unique-long-test-password-9381"}):
            with self.assertRaises(CommandError):
                call_command("provision_mentor")
        self.student.refresh_from_db()
        self.assertFalse(self.student.is_staff)
        with patch.dict("os.environ", {"MENTOR_BOOTSTRAP_EMAIL": "newmentor@example.com", "MENTOR_BOOTSTRAP_PASSWORD": "unique-long-test-password-9381"}):
            call_command("provision_mentor")
            call_command("provision_mentor")
        new = User.objects.get(username="newmentor@example.com")
        self.assertTrue(new.is_staff)
        self.assertTrue(new.has_perm("core.view_mentorshipplan"))
        self.assertFalse(new.is_superuser)

    def test_explicit_existing_mentor_promotion_requires_password(self):
        self.student.email = self.student.username
        self.student.save(update_fields=["email"])
        before_hash = self.student.password
        env = {"MENTOR_BOOTSTRAP_EMAIL": self.student.email, "MENTOR_BOOTSTRAP_PROMOTE_EXISTING": "1"}
        with patch.dict("os.environ", {**env, "MENTOR_BOOTSTRAP_PASSWORD": "wrong-password"}):
            with self.assertRaises(CommandError):
                call_command("provision_mentor")
        self.student.refresh_from_db()
        self.assertFalse(self.student.is_staff)
        with patch.dict("os.environ", {**env, "MENTOR_BOOTSTRAP_PASSWORD": "testing-only"}):
            call_command("provision_mentor")
        self.student.refresh_from_db()
        self.assertTrue(self.student.is_staff)
        self.assertTrue(self.student.has_perm("core.view_mentorshipplan"))
        self.assertTrue(self.student.has_perm("core.change_mentorshipplan"))
        self.assertFalse(self.student.is_superuser)
        self.assertEqual(self.student.password, before_hash)
        self.other.refresh_from_db()
        self.assertFalse(self.other.is_staff)


from .models import AssistantRun, AssistantQuota
from .assistant import ai_available, reserve_usage, AssistantLimit, provider_response, AssistantUnavailable
import json


@override_settings(PILOT_ACCESS=True)
class AssistantWorkspaceTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user("assistant-student@example.com", password="testing-only")
        self.other = User.objects.create_user("assistant-other@example.com", password="testing-only")
        self.client.force_login(self.student)

    def post_tool(self, tool, topic, query="Ejemplo ficticio", **kwargs):
        return self.client.post(reverse("assistant_tool", args=[tool]), {"topic": topic, "query": query, "mode": "guided", **kwargs})

    def test_all_guides_and_local_mode(self):
        self.assertContains(self.client.get(reverse("assistant_home")), "Guías gratuitas")
        for tool, topic, expected in (
            ("coach", "team", "PRÓXIMO PASO"), ("diagnosis", "cooler", "SEGURIDAD"),
            ("sales", "price", "AUTOEVALUACIÓN"), ("sop", "intake", "BORRADOR DE PROCEDIMIENTO"),
        ):
            with patch("core.assistant_views.provider_response") as provider:
                response = self.post_tool(tool, topic)
                self.assertEqual(response.status_code, 302)
                item = AssistantRun.objects.filter(user=self.student, tool=tool).get()
                self.assertEqual(item.mode, "guided")
                self.assertContains(self.client.get(response.url), expected)
                provider.assert_not_called()
        self.assertEqual(AssistantRun.objects.count(), 4)

    def test_no_ai_on_sqlite_or_without_optin(self):
        with patch.dict("os.environ", {"FDLV_AI_ENABLED":"1", "OPENAI_API_KEY":"fictitious", "FDLV_AI_MODEL":"test-model"}):
            self.assertFalse(ai_available())
            with patch("core.assistant_views.provider_response") as provider:
                result = self.post_tool("coach", "team", mode="ai")
                self.assertEqual(result.status_code, 200)
                self.assertEqual(AssistantRun.objects.count(), 0)
                provider.assert_not_called()

    def test_free_user_cannot_request_paid_ai_even_in_pilot(self):
        with patch("core.assistant_views.ai_available", return_value=True), patch("core.assistant_views.provider_response") as provider:
            self.assertEqual(self.post_tool("coach", "team", mode="ai", consent="on").status_code, 200)
            provider.assert_not_called()
            self.assertFalse(AssistantRun.objects.exists())
            self.assertFalse(AssistantQuota.objects.exists())

    def test_history_ownership_and_deletion(self):
        self.post_tool("coach", "team", "PRIVATE_TEST_NOTE")
        item = AssistantRun.objects.get()
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse("assistant_tool", args=["coach"])), "PRIVATE_TEST_NOTE")
        self.assertEqual(self.client.get(reverse("assistant_result", args=[item.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("assistant_delete", args=[item.pk])).status_code, 404)
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("assistant_delete", args=[item.pk])).status_code, 405)
        self.assertRedirects(self.client.post(reverse("assistant_delete", args=[item.pk])), reverse("assistant_tool", args=["coach"]))
        self.assertFalse(AssistantRun.objects.exists())

    def test_ai_requires_consent_and_reserves_usage(self):
        self.student.is_staff = True
        self.student.save(update_fields=["is_staff"])
        with patch.dict("os.environ", {"FDLV_AI_PILOT_USERNAME": self.student.username}), patch("core.assistant_views.ai_available", return_value=True), patch("core.assistant_views.provider_response", return_value="Respuesta ficticia de prueba") as provider:
            self.assertEqual(self.post_tool("coach", "team", mode="ai").status_code, 200)
            provider.assert_not_called()
            for tool, topic in (("coach", "team"), ("diagnosis", "cooler"), ("sales", "price"), ("sop", "intake")):
                self.assertEqual(self.post_tool(tool, topic, mode="ai", consent="on").status_code, 302)
            self.assertEqual(AssistantRun.objects.filter(mode="ai").count(), 4)
            self.assertEqual(AssistantQuota.objects.count(), 5)
            self.assertEqual(provider.call_count, 4)

    def test_pilot_denies_other_staff_and_unconfigured_admin(self):
        self.student.is_staff = True
        self.student.save(update_fields=["is_staff"])
        self.other.is_staff = True
        self.other.save(update_fields=["is_staff"])
        with patch("core.assistant_views.ai_available", return_value=True), patch("core.assistant_views.provider_response") as provider:
            with patch.dict("os.environ", {"FDLV_AI_PILOT_USERNAME": ""}):
                self.assertEqual(self.post_tool("coach", "team", mode="ai", consent="on").status_code, 200)
            with patch.dict("os.environ", {"FDLV_AI_PILOT_USERNAME": self.other.username}):
                self.assertEqual(self.post_tool("coach", "team", mode="ai", consent="on").status_code, 200)
            provider.assert_not_called()
            self.assertFalse(AssistantRun.objects.exists())
            self.assertFalse(AssistantQuota.objects.exists())

    def test_commercial_ai_is_explicitly_enabled_and_checks_entitlement(self):
        from datetime import timedelta
        from billing.models import Plan, Subscription
        plan = Plan.objects.create(code="mensual", name="Pro", price_usd=29)
        now = timezone.now()
        member = Subscription.objects.create(user=self.student, plan=plan, provider_subscription_id="test-pro",
            status="active", current_period_start=now-timedelta(days=1), current_period_end=now+timedelta(days=29))
        AssistantQuota.objects.create(key="pilot-lifetime:v1", count=50)
        with patch("core.assistant_views.ai_available", return_value=True), patch("core.assistant_views.provider_response", return_value="Respuesta Pro de prueba") as provider:
            with patch.dict("os.environ", {"FDLV_AI_PRO_ENABLED":"0"}):
                self.assertEqual(self.post_tool("coach", "team", mode="ai", consent="on").status_code, 200)
            with patch.dict("os.environ", {"FDLV_AI_PRO_ENABLED":"1", "FDLV_AI_PRO_MONTHLY_CAP":"1000", "FDLV_AI_PRO_DAILY_CAP":"100"}):
                self.assertEqual(self.post_tool("coach", "team", mode="ai", consent="on").status_code, 302)
                self.assertEqual(AssistantQuota.objects.get(pk="pilot-lifetime:v1").count, 50)
                self.client.force_login(self.other)
                self.assertEqual(self.post_tool("coach", "team", mode="ai", consent="on").status_code, 200)
                self.client.force_login(self.student)
                member.current_period_end = now-timedelta(seconds=1)
                member.save()
                self.assertEqual(self.post_tool("coach", "team", mode="ai", consent="on").status_code, 200)
            provider.assert_called_once()

    def test_private_student_trial_is_limited_and_never_grants_membership(self):
        from datetime import timedelta
        from billing.access import has_pro_access
        from billing.models import Subscription
        future = (timezone.now() + timedelta(hours=24)).isoformat()
        env = {"FDLV_AI_STUDENT_TEST_USER_ID": str(self.student.pk),
               "FDLV_AI_STUDENT_TEST_UNTIL": future, "FDLV_AI_PRO_ENABLED": "0"}
        with patch.dict("os.environ", env), patch("core.assistant_views.ai_available", return_value=True), patch(
                "core.assistant_views.provider_response", return_value="Respuesta privada ficticia") as provider:
            self.assertFalse(has_pro_access(self.student))
            self.assertContains(self.client.get(reverse("assistant_home")), "Acceso privado de prueba")
            self.assertEqual(self.post_tool("coach", "team", mode="ai").status_code, 200)
            provider.assert_not_called()
            self.client.force_login(self.other)
            self.assertEqual(self.post_tool("coach", "team", mode="ai", consent="on").status_code, 200)
            provider.assert_not_called()
            self.client.force_login(self.student)
            for _ in range(5):
                self.assertEqual(self.post_tool("coach", "team", mode="ai", consent="on").status_code, 302)
            self.assertEqual(self.post_tool("coach", "team", mode="ai", consent="on").status_code, 200)
            self.assertEqual(provider.call_count, 5)
            self.assertFalse(Subscription.objects.exists())
            self.assertFalse(AssistantQuota.objects.filter(key="pilot-lifetime:v1").exists())
            self.assertFalse(AssistantQuota.objects.filter(key__startswith="pro-month:").exists())
            with patch.dict("os.environ", {"FDLV_AI_STUDENT_TEST_UNTIL": (timezone.now()-timedelta(seconds=1)).isoformat()}):
                self.assertNotContains(self.client.get(reverse("assistant_home")), "Acceso privado de prueba")
                self.assertEqual(self.post_tool("coach", "team", mode="ai", consent="on").status_code, 200)
            self.assertEqual(provider.call_count, 5)

    def test_student_trial_fails_closed_for_bad_expiry_or_staff(self):
        from datetime import timedelta
        from core.assistant_views import student_test_allowed
        with patch.dict("os.environ", {"FDLV_AI_STUDENT_TEST_USER_ID": str(self.student.pk)}):
            for expiry in ("", "invalid", "2027-01-01T00:00:00", "2027-13-99T00:00:00Z"):
                with patch.dict("os.environ", {"FDLV_AI_STUDENT_TEST_UNTIL": expiry}):
                    self.assertFalse(student_test_allowed(self.student))
            self.student.is_staff = True
            with patch.dict("os.environ", {"FDLV_AI_STUDENT_TEST_UNTIL": (timezone.now()+timedelta(hours=24)).isoformat()}):
                self.assertFalse(student_test_allowed(self.student))

    def test_pilot_lifetime_cap(self):
        AssistantQuota.objects.create(key="pilot-lifetime:v1", count=50)
        with self.assertRaises(AssistantLimit):
            reserve_usage(self.student.pk)
        self.assertEqual(AssistantQuota.objects.count(), 1)

    def test_quota_independent_of_history(self):
        for i in range(10):
            reserve_usage(self.student.pk)
        with self.assertRaises(AssistantLimit):
            reserve_usage(self.student.pk)
        reserve_usage(self.other.pk)
        self.assertEqual(AssistantQuota.objects.get(key=f"day:{timezone.localdate():%Y-%m-%d}").count, 11)

    def test_monthly_quota_cannot_be_bypassed_by_history(self):
        AssistantQuota.objects.create(key=f"user-month:{self.student.pk}:{timezone.localdate():%Y-%m}", count=100)
        with self.assertRaises(AssistantLimit):
            reserve_usage(self.student.pk)
        self.assertFalse(AssistantRun.objects.exists())

    def test_provider_format_and_errors(self):
        class FakeResponse:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, *args):
                return json.dumps({"status": "completed", "output": [{"type":"message","content":[{"type":"output_text","text":"Respuesta de prueba"}]}]}).encode()
        with patch("core.assistant.ai_available", return_value=True), patch.dict("os.environ", {"OPENAI_API_KEY":"fake-only", "FDLV_AI_MODEL":"test-model"}), patch("core.assistant.urlopen", return_value=FakeResponse()) as request:
            self.assertEqual(provider_response("coach","team","Pregunta ficticia"), "Respuesta de prueba")
            payload = json.loads(request.call_args.args[0].data)
            self.assertFalse(payload["store"])
            self.assertEqual(payload["max_output_tokens"], 900)
            self.assertIn("Pregunta ficticia", payload["input"])
        with self.assertRaises(AssistantUnavailable):
            provider_response("coach", "team", "Sin proveedor")

    def test_invalid_tool_and_topic(self):
        self.assertEqual(self.client.get(reverse("assistant_tool", args=["unknown"])).status_code, 404)
        self.assertEqual(self.post_tool("coach", "unknown").status_code, 200)
        self.assertFalse(AssistantRun.objects.exists())

    @override_settings(PILOT_ACCESS=False)
    def test_free_guide_access_without_pilot(self):
        self.assertEqual(self.client.get(reverse("assistant_home")).status_code, 200)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("assistant_home")).status_code, 302)


from .models import CommunityPost, CommunityComment, CommunityReaction, CommunityReport
from .community import progress_summary
from billing.models import MembershipInterest, Subscription, PaymentEvent


@override_settings(PILOT_ACCESS=True)
class CommunityWorkspaceTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user("community-private@example.com", password="testing-only")
        self.other = User.objects.create_user("other-private@example.com", password="testing-only")
        self.mentor = User.objects.create_user("mentor-community@example.com", password="testing-only", is_staff=True)
        self.mentor.user_permissions.add(*Permission.objects.filter(content_type__app_label="core", codename__in=["view_mentorshipplan", "change_mentorshipplan"]))
        self.client.force_login(self.student)

    def create_post(self):
        self.assertRedirects(self.client.post(reverse("community_home"), {"kind":"milestone", "alias":"HVAC Estudiante", "title":"Primer proceso delegado", "body":"PRIVATE_PENDING_TEST", "consent":"on"}), reverse("community_home"))
        return CommunityPost.objects.get()

    def moderate(self, target, item, action):
        self.client.force_login(self.mentor)
        self.assertRedirects(self.client.post(reverse("community_moderation"), {"target":target,"id":item.pk,"action":action}), reverse("community_moderation"))
        item.refresh_from_db()

    def test_moderation_and_private_data(self):
        item = self.create_post()
        self.assertEqual(item.status, "pending")
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse("community_home")), "Primer proceso delegado")
        self.assertEqual(self.client.get(reverse("community_detail", args=[item.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("community_moderation")).status_code, 403)
        self.moderate("post", item, "publish")
        self.assertEqual(item.status, "published")
        self.client.force_login(self.other)
        response = self.client.get(reverse("community_detail", args=[item.pk]))
        self.assertContains(response, "PRIVATE_PENDING_TEST")
        self.assertNotContains(response, self.student.username)
        self.assertContains(response, "HVAC Estudiante")

    def test_comments_and_support(self):
        post = self.create_post()
        self.moderate("post", post, "publish")
        self.client.force_login(self.other)
        endpoint = reverse("community_detail", args=[post.pk])
        self.assertRedirects(self.client.post(endpoint, {"body":"Comentario ficticio","consent":"on"}), endpoint)
        comment = CommunityComment.objects.get()
        self.client.force_login(self.student)
        self.assertNotContains(self.client.get(endpoint), "Comentario ficticio")
        self.moderate("comment", comment, "publish")
        self.client.force_login(self.student)
        self.assertContains(self.client.get(endpoint), "Comentario ficticio")
        react = reverse("community_react", args=[post.pk])
        self.client.post(react, {"state":"add"})
        self.assertEqual(CommunityReaction.objects.count(), 0)
        self.client.force_login(self.other)
        self.client.post(react, {"state":"add"})
        self.client.post(react, {"state":"add"})
        self.assertEqual(CommunityReaction.objects.count(), 1)
        self.client.post(react, {"state":"remove"})
        self.assertEqual(CommunityReaction.objects.count(), 0)
        self.client.post(reverse("community_withdraw_comment",args=[comment.pk]))
        self.assertEqual(CommunityComment.objects.get().status, "hidden")

    def test_report_and_withdrawal(self):
        post = self.create_post()
        self.moderate("post", post, "publish")
        self.client.force_login(self.other)
        self.client.post(reverse("community_report", args=[post.pk]), {"reason":"Información no pertinente"})
        report = CommunityReport.objects.get()
        self.assertFalse(report.resolved)
        self.assertEqual(self.client.post(reverse("community_withdraw",args=[post.pk])).status_code,404)
        self.moderate("post", post, "hide")
        self.assertEqual(post.status,"hidden")
        report.refresh_from_db()
        self.assertTrue(report.resolved)
        self.moderate("post", post, "publish")
        self.assertEqual(post.status,"hidden")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("community_detail",args=[post.pk])).status_code,404)

    def test_consent_and_progress(self):
        self.client.post(reverse("community_home"), {"kind":"milestone","title":"Sin permiso","body":"ejemplo"})
        self.assertFalse(CommunityPost.objects.exists())
        self.assertEqual(progress_summary(self.student)["points"],0)
        post=self.create_post()
        self.assertEqual(progress_summary(self.student)["points"],0)
        self.moderate("post",post,"publish")
        self.assertEqual(progress_summary(self.student)["points"],5)
        self.client.force_login(self.student)
        self.assertContains(self.client.get(reverse("community_home")),"5 pts")
        self.assertContains(self.client.get(reverse("community_home")),"Inicio")

    @override_settings(PILOT_ACCESS=False)
    def test_community_access_required(self):
        self.assertRedirects(self.client.get(reverse("community_home")),reverse("dashboard"))
        self.client.logout()
        self.assertEqual(self.client.get(reverse("community_home")).status_code,302)

    def test_memberships_nonbinding(self):
        endpoint=reverse("memberships")
        self.assertContains(self.client.get(endpoint),"sin cobros")
        self.client.post(endpoint,{"action":"interest","tier":"single"})
        self.assertFalse(MembershipInterest.objects.exists())
        self.assertRedirects(self.client.post(endpoint,{"action":"interest","tier":"six_month","consent":"on"}),endpoint)
        item=MembershipInterest.objects.get()
        self.assertEqual(item.tier,"six_month")
        self.assertEqual(Subscription.objects.count(),0)
        self.assertEqual(PaymentEvent.objects.count(),0)
        self.assertEqual(self.client.get(reverse("membership_requests")).status_code,403)
        self.client.force_login(self.mentor)
        self.assertContains(self.client.get(reverse("membership_requests")),self.student.username)
        self.client.post(reverse("membership_requests"),{"id":item.pk})
        item.refresh_from_db()
        self.assertEqual(item.status,"reviewed")
        self.client.force_login(self.student)
        self.client.post(endpoint,{"action":"withdraw"})
        item.refresh_from_db()
        self.assertEqual(item.status,"withdrawn")

    @override_settings(PILOT_ACCESS=False)
    def test_membership_interest_never_grants_access(self):
        self.client.post(reverse("memberships"),{"action":"interest","tier":"implementation","consent":"on"})
        self.assertTrue(MembershipInterest.objects.exists())
        self.assertRedirects(self.client.get(reverse("community_home")),reverse("dashboard"))

