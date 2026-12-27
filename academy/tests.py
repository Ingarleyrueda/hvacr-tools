from importlib import import_module
from types import SimpleNamespace
from django.apps import apps
from django.db import connection
from django.core.management import call_command
from django.contrib.auth.models import User, Permission
from django.test import TestCase, override_settings
from django.urls import reverse
from core.models import BusinessAssessment
from billing.programs import assign_program
from django.utils import timezone
from .models import BookingConfiguration, Mundo, Lesson, MentoringRequest, Enrollment
from .booking import SQUARE_CATALOGUE_URL, SQUARE_SINGLE_URL, SQUARE_PACKAGE_URL, WORLDS


@override_settings(PILOT_ACCESS=True)
class MentoringBookingTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user("student@example.com", password="testing-only")
        self.other = User.objects.create_user("other@example.com")
        self.mentor = User.objects.create_user("mentor@example.com", is_staff=True)
        self.mentor.user_permissions.add(*Permission.objects.filter(content_type__app_label="core", codename__in=["view_mentorshipplan", "change_mentorshipplan"]))
        self.mundo = Mundo.objects.create(slug="equipo-delegacion", name="Equipo y Delegación", description="Equipo", order=6)
        self.second = Mundo.objects.create(slug="termostato", name="Termostato", description="Mentalidad", order=1)
        self.endpoint = reverse("academy:detail", args=[self.mundo.slug])
        self.client.force_login(self.student)

    def test_priority_and_placeholder(self):
        BusinessAssessment.objects.create(user=self.student, entrepreneur="A", company="B", mindset=8, technical=8, sales=8, marketing=8, operations=8, team=2)
        Lesson.objects.create(mundo=self.mundo, title="Bienvenida", content="Contenido pendiente de cargar.", order=1)
        real = Lesson.objects.create(mundo=self.mundo, title="Primer sistema", content="Contenido real", order=2)
        response = self.client.get(reverse("academy:list"))
        self.assertEqual(response.context["priorities"][0][1], self.mundo)
        response = self.client.get(self.endpoint)
        self.assertContains(response, "Primer sistema")
        self.assertNotContains(response, "Contenido pendiente de cargar.")
        self.assertContains(response, "$100 USD")
        self.assertContains(response, "30 minutos")
        self.assertContains(response, SQUARE_SINGLE_URL)
        self.assertNotContains(response, SQUARE_PACKAGE_URL)
        self.assertNotContains(response, SQUARE_CATALOGUE_URL)
        self.assertEqual(self.client.get(reverse("academy:lesson", args=[self.mundo.slug, real.pk])).status_code, 200)

    def test_requests_and_isolation(self):
        assign_program(self.student, self.mentor, "six_month", timezone.localdate())
        payload = {"goal": "Delegar una tarea", "mode": "package"}
        self.assertRedirects(self.client.post(self.endpoint, payload), self.endpoint)
        item = MentoringRequest.objects.get()
        self.assertEqual(item.mode, "package")
        self.assertEqual(self.client.post(self.endpoint, payload).status_code, 200)
        self.assertEqual(MentoringRequest.objects.count(), 1)
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(self.endpoint), "Delegar una tarea")
        self.assertEqual(self.client.post(reverse("academy:withdraw_request", args=[item.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("academy:mentor_requests")).status_code, 403)
        self.client.force_login(self.mentor)
        self.assertContains(self.client.get(reverse("academy:mentor_requests")), "Delegar una tarea")
        self.assertContains(self.client.get(reverse("academy:mentor_requests")), SQUARE_PACKAGE_URL)
        self.client.post(reverse("academy:mentor_requests"), {"action":"review","id":item.pk})
        item.refresh_from_db()
        self.assertEqual(item.status, "reviewed")

    def test_square_configuration_only_mentor_and_specific_link(self):
        endpoint = reverse("academy:mentor_requests")
        fake = "https://book.squareup.com/appointments/example/location/example/services/example"
        self.assertEqual(self.client.post(endpoint, {"action":"configure","single_session_url":fake,"confirmed":"on"}).status_code, 403)
        self.client.force_login(self.mentor)
        for url in (SQUARE_CATALOGUE_URL, "https://bad.example/appointments/services/id", fake+"?other=1"):
            self.assertEqual(self.client.post(endpoint, {"action":"configure","single_session_url":url,"confirmed":"on"}).status_code, 200)
            self.assertFalse(BookingConfiguration.objects.exists())
        self.assertEqual(self.client.post(endpoint, {"action":"configure","single_session_url":fake}).status_code, 200)
        self.assertFalse(BookingConfiguration.objects.exists())
        self.assertRedirects(self.client.post(endpoint, {"action":"configure","single_session_url":fake,"confirmed":"on"}),endpoint)
        self.client.force_login(self.student)
        self.assertContains(self.client.get(self.endpoint), fake)
        self.assertNotContains(self.client.get(self.endpoint), SQUARE_CATALOGUE_URL)
        self.client.force_login(self.mentor)
        self.client.post(endpoint, {"action":"configure","single_session_url":""})
        self.client.force_login(self.student)
        self.assertNotContains(self.client.get(self.endpoint), fake)
        self.assertNotContains(self.client.get(self.endpoint), SQUARE_SINGLE_URL)

    def test_catalog_prices(self):
        page = self.client.get(reverse("memberships"))
        for price in ("$100 USD", "$3,000 USD", "$12,000 USD"):
            self.assertContains(page, price)
        self.assertContains(page, "$29 USD/mes")
        self.assertContains(page, "30 minutos")
        self.assertContains(page, SQUARE_SINGLE_URL)
        self.assertNotContains(page, SQUARE_PACKAGE_URL)


class WorldPromiseTests(TestCase):
    def test_alignment_preserves_records_and_public_promises(self):
        user = User.objects.create_user("worlds@example.com")
        legacy = Mundo.objects.create(slug="termostato", name="Mundo 1 — Termostato", description="Configuración del termostato", order=1)
        existing_pk = legacy.pk
        lesson = Lesson.objects.create(mundo=legacy, title="Material existente", content="Contenido")
        enrollment = Enrollment.objects.create(user=user, mundo=legacy)
        request = MentoringRequest.objects.create(user=user, mundo=legacy, goal="Planificar", mode="single")
        migration = import_module("academy.migrations.0004_align_business_worlds")
        migration.align_worlds(apps, SimpleNamespace(connection=connection))
        call_command("seed_data")
        legacy.refresh_from_db()
        self.assertEqual(legacy.pk, existing_pk)
        self.assertEqual(legacy.name, WORLDS["termostato"][0])
        self.assertTrue(Lesson.objects.filter(pk=lesson.pk, mundo=legacy).exists())
        self.assertTrue(Enrollment.objects.filter(pk=enrollment.pk, mundo=legacy).exists())
        self.assertTrue(MentoringRequest.objects.filter(pk=request.pk, mundo=legacy).exists())
        self.assertEqual(Mundo.objects.count(), 6)
        home = self.client.get(reverse("home"))
        academy = self.client.get(reverse("academy:list"))
        self.client.force_login(user)
        for slug, (name, description, _) in WORLDS.items():
            detail = self.client.get(reverse("academy:detail", args=[slug]))
            for page in (home, academy, detail):
                self.assertContains(page, name)
                self.assertContains(page, description)
        self.assertNotContains(home, "Configuración del termostato")
        self.assertEqual([m.name for m in Mundo.objects.all()], [
            "Mundo 1 — Termostato",
            "Mundo 2 — Máquina de Cierres",
            "Mundo 3 — Imán de Clientes",
            "Mundo 4 — Sistemas Técnicos",
            "Mundo 5 — Dinero y Rentabilidad",
            "Mundo 6 — Equipo y Delegación",
        ])
        self.assertNotContains(home, "Sistemas de HVACR, cálculos y mantenimiento.")
