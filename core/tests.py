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
    def test_inactive_user_cannot_save(self):
        self.assertRedirects(self.client.post(reverse("assessment"), self.assessment), reverse("dashboard"))
        self.assertEqual(BusinessAssessment.objects.count(), 0)

    def test_public_signup_cannot_choose_admin(self):
        self.client.logout()
        self.assertNotContains(self.client.get(reverse("signup")), 'value="admin"')
        self.client.post(reverse("signup"), {"username": "admin-try@example.com", "password1": "long-test-password", "password2": "long-test-password", "user_type": "admin"})
        self.assertFalse(User.objects.filter(username="admin-try@example.com").exists())
