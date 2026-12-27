from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .business import break_even, recover_time, sales_goal, cost_per_hour
from .models import CalculationRun


@override_settings(PILOT_ACCESS=False)
class BusinessCalculatorTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("example@example.com")
        self.client.force_login(self.user)

    def test_cost_per_hour(self):
        self.assertEqual(cost_per_hour({"payroll": 8000, "overhead": 4000, "billable_hours": 160}),
                         {"total": 12000.0, "cost_per_hour": 75.0})
        self.assertEqual(cost_per_hour({"payroll": 100, "overhead": 0, "billable_hours": 3})["cost_per_hour"], 33.34)
        with self.assertRaises(ValueError):
            cost_per_hour({"payroll": 0, "overhead": 0, "billable_hours": 3})

    def test_break_even(self):
        self.assertEqual(break_even({"fixed": 6000, "ticket": 450, "variable": 200, "target_profit": 4000}),
                         {"contribution": 250.0, "services": 24, "revenue": 10800.0, "target_services": 40, "target_revenue": 18000.0})
        with self.assertRaises(ValueError):
            break_even({"fixed": 200, "ticket": 100, "variable": 100, "target_profit": 0})

    def test_sales_goal_ceil(self):
        self.assertEqual(sales_goal({"goal": 20000, "ticket": 1000, "close_rate": 30}),
                         {"jobs": 20, "quotes": 67, "projected_revenue": 20000.0})

    def test_delegation(self):
        self.assertEqual(recover_time({"current_hours": 60, "delegable_hours": 16, "supervision_hours": 4}),
                         {"recovered_week": 12.0, "remaining": 48.0, "recovered_four_weeks": 48.0})
        with self.assertRaises(ValueError):
            recover_time({"current_hours": 60, "delegable_hours": 16, "supervision_hours": 17})

    def test_free_tools_and_examples(self):
        from core.models import ProspectProfile
        slugs = ["costo-hora-real", "punto-equilibrio", "meta-ventas", "recupera-tiempo"]
        for slug in slugs:
            url = reverse("calculators:run", args=[slug])
            self.assertContains(self.client.get(reverse("funnel_tools")), url)
            self.assertContains(self.client.get(reverse("calculators:list")), url)
            self.assertContains(self.client.get(url+"?ejemplo=1"), "Ejemplo ilustrativo")
        self.assertFalse(CalculationRun.objects.exists())
        ProspectProfile.objects.create(user=self.user, challenge="team")
        self.assertContains(self.client.get(reverse("funnel_tools")), reverse("calculators:run", args=["recupera-tiempo"]))
        self.client.logout()
        self.assertEqual(self.client.get(reverse("calculators:run", args=[slugs[0]])).status_code, 302)

    def test_result_history_private(self):
        url = reverse("calculators:run", args=["costo-hora-real"])
        response = self.client.post(url, {"payroll": 8000, "overhead": 4000, "billable_hours": 160})
        self.assertContains(response, "Costo mínimo por hora facturable")
        self.assertContains(response, "75,00")
        self.assertEqual(CalculationRun.objects.filter(user=self.user).count(), 1)
        self.assertContains(self.client.get(url), "Mis últimos cálculos")
        other = User.objects.create_user("other@example.com")
        self.client.force_login(other)
        self.assertNotContains(self.client.get(url), "Mis últimos cálculos")

    def test_reject_invalid_values(self):
        url = reverse("calculators:run", args=["costo-hora-real"])
        for value in ["NaN", "inf", "-1", "0", "1e999", "100000001"]:
            response = self.client.post(url, {"payroll": 8000, "overhead": 4000, "billable_hours": value})
            self.assertContains(response, "role=\"alert\"")
        response = self.client.post(reverse("calculators:run", args=["punto-equilibrio"]),
                                    {"fixed": 6000, "ticket": 200, "variable": 200, "target_profit": 100})
        self.assertContains(response, "El ticket promedio debe superar")
        self.assertFalse(CalculationRun.objects.exists())

    def test_technical_units(self):
        response = self.client.post(reverse("calculators:run", args=["cfm-requerido"]), {"btu_h":"12000", "delta_t_f":"20"})
        self.assertContains(response, "Caudal de aire estimado")
        self.assertContains(response, "CFM")
        self.assertContains(response, "555,6")
