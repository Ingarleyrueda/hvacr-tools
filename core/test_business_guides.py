from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .business_guides import BY_SLUG, WORLDS
from .models import BusinessWorksheet, ProspectProfile


@override_settings(PILOT_ACCESS=False)
class BusinessGuideTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user("student-world@example.com")
        self.other = User.objects.create_user("other-world@example.com")
        self.client.force_login(self.student)

    def data(self, slug, **overrides):
        values = {field["key"]: "Respuesta de prueba" for field in BY_SLUG[slug]["fields"]}
        values.update(action="Acción de prueba", due_on=timezone.localdate().isoformat(),
                      evidence="Evidencia de prueba")
        values.update(overrides)
        return values

    def test_all_six_free_and_linked(self):
        self.assertEqual(len(WORLDS), 6)
        catalog = self.client.get(reverse("business_worksheets"))
        self.assertContains(catalog, "0/6")
        self.assertContains(self.client.get(reverse("funnel_tools")), reverse("business_worksheets"))
        for world in WORLDS:
            url = reverse("business_worksheet", args=[world["slug"]])
            self.assertContains(catalog, url)
            self.assertContains(self.client.get(url), world["title"])
            self.assertRedirects(self.client.post(url, self.data(world["slug"])), url)
        self.assertEqual(BusinessWorksheet.objects.filter(user=self.student).count(), 6)
        self.assertContains(self.client.get(reverse("business_worksheets")), "6/6")
        self.client.logout()
        self.assertEqual(self.client.get(reverse("business_worksheets")).status_code, 302)

    def test_save_update_complete_and_recommendation(self):
        ProspectProfile.objects.create(user=self.student, challenge="sales")
        response = self.client.get(reverse("business_worksheets"))
        suggested = [item for item in response.context["worlds"] if item["recommended"]]
        self.assertEqual(suggested[0]["guide"]["slug"], "maquina-cierres")
        path = reverse("business_worksheet", args=["maquina-cierres"])
        self.assertRedirects(self.client.post(path, self.data("maquina-cierres")), path)
        self.assertContains(self.client.get(path), "Copiar mi plan")
        self.assertRedirects(self.client.post(path, self.data("maquina-cierres", action="Revisar dos cotizaciones", completed="on")), path)
        item = BusinessWorksheet.objects.get(user=self.student)
        self.assertEqual(item.action, "Revisar dos cotizaciones")
        self.assertTrue(item.completed)
        self.assertContains(self.client.get(reverse("business_worksheets")), "1/6 acciones ejecutadas")
        self.assertContains(self.client.get(reverse("funnel_tools")), "1 acción ejecutada")

    def test_private_and_delete(self):
        path = reverse("business_worksheet", args=["finanzas"])
        delete = reverse("business_worksheet_delete", args=["finanzas"])
        self.client.post(path, self.data("finanzas", action="PRIVATE_DEMO"))
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(path), "PRIVATE_DEMO")
        self.assertEqual(self.client.post(delete, {"confirm":"yes"}).status_code, 404)
        self.assertRedirects(self.client.post(path, self.data("finanzas")), path)
        self.assertEqual(BusinessWorksheet.objects.count(), 2)
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(delete).status_code, 405)
        self.client.post(delete)
        self.assertEqual(BusinessWorksheet.objects.count(), 2)
        self.assertRedirects(self.client.post(delete, {"confirm":"yes"}), reverse("business_worksheets"))
        self.assertFalse(BusinessWorksheet.objects.filter(user=self.student).exists())
        self.assertTrue(BusinessWorksheet.objects.filter(user=self.other).exists())

    def test_invalid_and_csrf(self):
        path = reverse("business_worksheet", args=["equipo"])
        self.assertEqual(self.client.post(path, self.data("equipo", task="", due_on="invalid")).status_code, 200)
        self.assertEqual(self.client.post(path, self.data("equipo", action="a"*301)).status_code, 200)
        self.assertEqual(self.client.get(reverse("business_worksheet", args=["fake"])).status_code, 404)
        self.assertFalse(BusinessWorksheet.objects.exists())
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.student)
        self.assertEqual(client.post(path, self.data("equipo")).status_code, 403)
