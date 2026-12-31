from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User


class StudentSignupTests(TestCase):
    def test_student_registration(self):
        data = {"username":"new@example.com", "first_name":"Nuevo", "last_name":"Estudiante", "business_name":"Mi HVAC", "user_type":"business_owner", "password1":"New-user-9376-safe", "password2":"New-user-9376-safe"}
        self.assertRedirects(self.client.post(reverse("signup"),data),reverse("dashboard"))
        student = User.objects.get(username="new@example.com")
        self.assertEqual(student.profile.business_name,"Mi HVAC")
        self.assertEqual(student.first_name,"Nuevo")
        self.assertFalse(student.is_staff)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("signup")).status_code,200)
        self.assertContains(self.client.get(reverse("signup")),"Nombre de tu empresa")
        self.assertEqual(self.client.post(reverse("signup"),dict(data,username="bad@test.com",user_type="admin")).status_code,200)
        self.assertFalse(User.objects.filter(username="bad@test.com").exists())


class RecoveryAndLegalTests(TestCase):
    def test_legal_support_pages(self):
        from accounts.legal import SUPPORT_EMAIL, OPERATOR
        for route in ("legal_terms", "legal_privacy", "support"):
            response = self.client.get(reverse(route))
            self.assertContains(response, SUPPORT_EMAIL)
            self.assertContains(response, OPERATOR)
        self.assertContains(self.client.get(reverse("login")), "¿Olvidaste tu contraseña?")

    def test_reset_inactive_without_smtp(self):
        from unittest.mock import patch
        User.objects.create_user("someone",email="student@example.com",password="safe-old-password-123")
        with patch("accounts.recovery.ready",return_value=False),patch("django.contrib.auth.forms.PasswordResetForm.save") as send:
            self.assertContains(self.client.get(reverse("password_reset")),"todavía no está habilitado")
            self.assertRedirects(self.client.post(reverse("password_reset"),{"email":"student@example.com"}),
                                 reverse("password_reset_done"))
            send.assert_not_called()

    def test_reset_token_canonical_host_single_use_and_generic_response(self):
        from unittest.mock import patch
        from django.core import mail
        user = User.objects.create_user("someone",email="student@example.com",password="safe-old-password-123")
        with patch("accounts.recovery.ready",return_value=True):
            for email in ("unknown@example.com","student@example.com"):
                self.assertRedirects(self.client.post(reverse("password_reset"),{"email":email}),reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox),1)
        body=mail.outbox[0].body
        url=next(line for line in body.splitlines() if line.startswith("https://ignicionhvacr.com/"))
        path=url.removeprefix("https://ignicionhvacr.com")
        response=self.client.get(path)
        confirmation=response.url
        result=self.client.post(confirmation,{"new_password1":"New-safe-Password-9376","new_password2":"New-safe-Password-9376"})
        self.assertRedirects(result,reverse("password_reset_complete"))
        user.refresh_from_db()
        self.assertTrue(user.check_password("New-safe-Password-9376"))
        self.assertContains(self.client.get(path),"no es válido")

    def test_recovery_rate_limit(self):
        from accounts.recovery import reserve
        from accounts.models import PasswordResetBucket
        for _ in range(3):
            self.assertTrue(reserve("student@example.com"))
        self.assertFalse(reserve("STUDENT@example.com"))
        self.assertFalse(PasswordResetBucket.objects.filter(key="student@example.com").exists())
