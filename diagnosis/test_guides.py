from django.contrib.auth.models import User
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from calculators.definitions import calc_superheat_subcool
from calculators.models import CalculationRun
from .guides import GUIDES, summarize
from .models import TechnicalGuideRun


@override_settings(PILOT_ACCESS=False)
class TechnicalGuideTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user("tech@example.com")
        self.other = User.objects.create_user("other@example.com")
        self.client.force_login(self.student)

    def data(self, **kwargs):
        value = dict(equipment="Demo model", safety="unknown", observations="Lecturas pendientes",
                     **{f"check_{i}": "pending" for i in range(6)})
        value.update(kwargs)
        return value

    def test_retired_guides_hidden_and_no_new_records(self):
        hub = reverse("funnel_tools")
        catalog = reverse("diagnosis:guide_list")
        self.assertRedirects(self.client.get(catalog), hub)
        for route in (hub, reverse("dashboard"), reverse("calculators:list")):
            self.assertNotContains(self.client.get(route), catalog)
        for guide in GUIDES:
            url = reverse("diagnosis:guide_run", args=[guide["slug"]])
            self.assertRedirects(self.client.get(url), hub)
            self.assertRedirects(self.client.post(url, self.data()), hub)
        self.assertFalse(TechnicalGuideRun.objects.exists())
        self.client.logout()
        self.assertEqual(self.client.get(catalog).status_code, 302)

    def test_save_resume_and_progress(self):
        run = TechnicalGuideRun.objects.create(user=self.student, guide_slug="walk-in-cooler")
        detail = reverse("diagnosis:guide_edit", args=[run.guide_slug, run.pk])
        response = self.client.post(detail, self.data(check_0="observed", check_1="issue", check_2="na"))
        run.refresh_from_db()
        self.assertContains(self.client.get(reverse("funnel_tools")), reverse("diagnosis:guide_list"))
        self.assertContains(self.client.get(reverse("diagnosis:guide_list")), detail)
        self.assertRedirects(response, detail)
        page = self.client.get(detail)
        self.assertContains(page, "Lecturas pendientes")
        self.assertContains(page, "Hallazgos")
        summary = summarize(GUIDES[0], run.checks, run.safety)
        self.assertEqual((summary["reviewed"], summary["issues"], summary["pending"]), (3, 1, 3))
        self.assertRedirects(self.client.post(detail, self.data(safety="yes", check_0="issue")), detail)
        run.refresh_from_db()
        self.assertTrue(summarize(GUIDES[0], run.checks, run.safety)["stop"])
        self.assertContains(self.client.get(detail), "Detén el trabajo")
        self.assertEqual(TechnicalGuideRun.objects.count(), 1)

    def test_private_history_and_post(self):
        run = TechnicalGuideRun.objects.create(user=self.student, guide_slug="walk-in-cooler", equipment="PRIVATE DEMO")
        edit = reverse("diagnosis:guide_edit", args=[run.guide_slug, run.pk])
        delete = reverse("diagnosis:guide_delete", args=[run.guide_slug, run.pk])
        self.client.force_login(self.other)
        self.assertRedirects(self.client.get(reverse("diagnosis:guide_list")), reverse("funnel_tools"))
        self.assertNotContains(self.client.get(reverse("funnel_tools")), "PRIVATE DEMO")
        self.assertEqual(self.client.get(edit).status_code, 404)
        self.assertEqual(self.client.post(edit, self.data()).status_code, 404)
        self.assertEqual(self.client.post(delete, {"confirm":"yes"}).status_code, 404)
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(delete).status_code, 405)
        self.client.post(delete)
        self.assertTrue(TechnicalGuideRun.objects.exists())
        self.assertRedirects(self.client.post(delete, {"confirm":"yes"}), reverse("diagnosis:guide_list"), target_status_code=302)
        self.assertFalse(TechnicalGuideRun.objects.exists())

    def test_invalid_submission(self):
        run = TechnicalGuideRun.objects.create(user=self.student, guide_slug="rtu")
        path = reverse("diagnosis:guide_edit", args=[run.guide_slug, run.pk])
        self.assertEqual(self.client.post(path, self.data(check_0="invented")).status_code, 200)
        self.assertEqual(self.client.post(path, self.data(observations="a"*1801)).status_code, 200)
        run.refresh_from_db()
        self.assertEqual(run.observations, "")
        self.assertEqual(run.checks, {})
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.student)
        self.assertEqual(client.post(path, self.data()).status_code, 403)

    def test_superheat_subcooling(self):
        inputs = {"suction_temp":55, "dew_temp":40, "bubble_temp":100, "liquid_temp":90}
        self.assertEqual(calc_superheat_subcool(inputs), {"superheat":15.0, "subcool":10.0})
        self.assertEqual(calc_superheat_subcool(dict(inputs, suction_temp=-10, dew_temp=-20))["superheat"], 10.0)
        url = reverse("calculators:run", args=["superheat-subcooling"])
        response = self.client.post(url, inputs)
        self.assertContains(response, "Superheat")
        self.assertContains(response, "Subcooling")
        self.assertEqual(CalculationRun.objects.get(user=self.student).results, {"superheat":15.0, "subcool":10.0})
        self.client.post(url, dict(inputs, suction_temp="NaN"))
        self.assertEqual(CalculationRun.objects.count(), 1)
