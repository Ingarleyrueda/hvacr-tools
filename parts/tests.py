from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse


@override_settings(PILOT_ACCESS=True)
class RetiredPartsSectionTests(TestCase):
    def test_public_home_and_old_parts_url(self):
        self.assertNotContains(self.client.get(reverse("home")), 'href="/parts/"')
        self.assertNotContains(self.client.get(reverse("home")), "Búsqueda de piezas")
        self.assertRedirects(self.client.get(reverse("parts:search")), reverse("home"))

    def test_student_navigation_and_dashboard(self):
        user = get_user_model().objects.create_user("parts-retirement@example.com")
        self.client.force_login(user)
        for name in ("home", "dashboard"):
            response = self.client.get(reverse(name))
            self.assertNotContains(response, 'href="/parts/"')
            self.assertNotContains(response, "Búsqueda de piezas")
            self.assertNotContains(response, "<h3>Repuestos</h3>", html=True)
        self.assertRedirects(self.client.get(reverse("parts:search"), {"q": "demo"}), reverse("home"))
