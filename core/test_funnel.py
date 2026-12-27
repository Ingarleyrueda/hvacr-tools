from django.contrib.auth.models import Permission, User
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.models import Profile
from academy.booking import SQUARE_SINGLE_URL
from academy.models import BookingConfiguration
from .models import BusinessAssessment, ProspectProfile


@override_settings(PILOT_ACCESS=False)
class FunnelTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user("student@example.com", password="test-pass-2026!")
        self.other = User.objects.create_user("other@example.com", password="test-pass-2026!")
        self.mentor = User.objects.create_user("mentor@example.com", is_staff=True)
        self.mentor.user_permissions.add(*Permission.objects.filter(
            content_type__app_label="core", codename__in=["view_mentorshipplan", "change_mentorshipplan"]
        ))
        self.data = dict(role="owner", revenue="10to25k", team="1to2", challenge="finance", goal="Mejorar margen")
        self.signup = dict(username="lead@example.com", first_name="Lead", last_name="Test",
                           business_name="Lead HVAC", user_type="business_owner",
                           password1="very-strong-pass-2026!", password2="very-strong-pass-2026!")

    def test_landing_and_funnel_registration(self):
        response = self.client.get(reverse("funnel_start"))
        self.assertContains(response, "Crear mi cuenta gratuita")
        self.assertContains(response, reverse("signup")+"?next="+reverse("lead_profile"))
        path = reverse("signup")+"?next="+reverse("lead_profile")
        self.assertRedirects(self.client.post(path, self.signup), reverse("lead_profile"))
        lead = ProspectProfile.objects.get(user__username=self.signup["username"])
        self.assertEqual(lead.stage, ProspectProfile.Stage.NEW)
        self.assertIsNone(lead.completed_at)

    def test_normal_signup_and_external_next_still_dashboard(self):
        self.assertRedirects(self.client.post(reverse("signup")+"?next=https://outside.example", self.signup), reverse("dashboard"))
        self.assertFalse(ProspectProfile.objects.exists())

    def test_existing_login_and_signup_navigation(self):
        url = reverse("login")+"?next="+reverse("lead_profile")
        self.assertContains(self.client.get(url), 'name="next"')
        self.assertRedirects(self.client.post(url, {"username": self.student.username, "password": "test-pass-2026!"}), reverse("lead_profile"))
        self.assertFalse(ProspectProfile.objects.exists())

    def test_skip_free_tools_and_resubmit(self):
        self.client.force_login(self.student)
        self.assertRedirects(self.client.post(reverse("lead_profile"), {"action":"skip"}), reverse("funnel_tools"))
        lead = ProspectProfile.objects.get(user=self.student)
        self.assertIsNone(lead.completed_at)
        for route in ("funnel_tools", "assessment", "quote", "diagnosis:new", "calculators:list", "assistant_home"):
            self.assertEqual(self.client.get(reverse(route)).status_code, 200, route)
        self.assertRedirects(self.client.post(reverse("lead_profile"), self.data), reverse("funnel_tools"))
        lead.refresh_from_db()
        self.assertEqual(lead.stage, ProspectProfile.Stage.PROFILE)
        self.assertIsNotNone(lead.completed_at)
        self.assertContains(self.client.get(reverse("funnel_tools")), "Cotiza con Ganancia")
        self.assertContains(self.client.get(reverse("funnel_tools")), SQUARE_SINGLE_URL)
        self.assertRedirects(self.client.post(reverse("lead_profile"), self.data | {"goal":"Editar meta"}), reverse("funnel_tools"))
        self.assertEqual(ProspectProfile.objects.count(), 1)
        lead.refresh_from_db()
        self.assertEqual(lead.goal, "Editar meta")

    def test_phone_consent_and_revocation(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(reverse("lead_profile"), self.data | {"contact_opt_in":"on", "whatsapp":"bad"}).status_code, 200)
        self.assertFalse(ProspectProfile.objects.exists())
        self.client.post(reverse("lead_profile"), self.data | {"contact_opt_in":"on","whatsapp":"+1 574 555 0101"})
        lead = ProspectProfile.objects.get(user=self.student)
        self.assertTrue(lead.contact_opt_in)
        self.assertTrue(lead.whatsapp)
        self.client.post(reverse("lead_profile"), self.data | {"whatsapp":"+1 574 555 0101"})
        lead.refresh_from_db()
        self.assertFalse(lead.contact_opt_in)
        self.assertEqual(lead.whatsapp, "")

    def test_invalid_profile_does_not_save(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(reverse("lead_profile"), self.data | {"revenue":"unknown"}).status_code, 200)
        self.assertFalse(ProspectProfile.objects.exists())

    def test_mentor_permissions_and_filters(self):
        lead = ProspectProfile.objects.create(user=self.student, **self.data)
        ProspectProfile.objects.create(user=self.other, role="employee", goal="PRIVATE_OTHER")
        url = reverse("mentor_prospects")
        stage_url = reverse("prospect_stage", args=[lead.pk])
        self.assertEqual(self.client.get(url).status_code, 302)
        for user in (self.student, self.other, User.objects.create_user("staff@example.com", is_staff=True)):
            self.client.force_login(user)
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(stage_url, {"stage":"confirmed"}).status_code, 403)
        self.client.force_login(self.mentor)
        self.assertContains(self.client.get(url+"?role=owner"), self.student.username)
        self.assertNotContains(self.client.get(url+"?role=owner"), self.other.username)
        self.assertEqual(self.client.get(stage_url).status_code, 405)
        self.assertRedirects(self.client.post(stage_url, {"stage":"confirmed"}), url)
        lead.refresh_from_db()
        self.assertEqual(lead.stage, "confirmed")
        self.client.force_login(self.student)
        self.client.post(reverse("lead_profile"), self.data | {"stage":"client", "user":self.other.pk})
        lead.refresh_from_db()
        self.assertEqual(lead.stage, "confirmed")
        self.assertNotContains(self.client.get(reverse("lead_profile")), "PRIVATE_OTHER")

    def test_mentor_panel_shows_latest_assessment(self):
        ProspectProfile.objects.create(user=self.student, **self.data)
        BusinessAssessment.objects.create(user=self.student, entrepreneur="A", company="A", mindset=8,
                                          technical=8, sales=8, marketing=8, operations=8, team=8)
        self.client.force_login(self.mentor)
        self.assertContains(self.client.get(reverse("mentor_prospects")), "Consolidación")

    def test_disabled_booking_not_exposed(self):
        self.client.force_login(self.student)
        BookingConfiguration.objects.update_or_create(pk=1, defaults={"single_session_url":""})
        self.assertNotContains(self.client.get(reverse("funnel_tools")), SQUARE_SINGLE_URL)

    def test_csrf_on_sensitive_post(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.student)
        self.assertEqual(client.post(reverse("lead_profile"), self.data).status_code, 403)
        client.force_login(self.mentor)
        lead = ProspectProfile.objects.create(user=self.student)
        self.assertEqual(client.post(reverse("prospect_stage", args=[lead.pk]), {"stage":"client"}).status_code, 403)
