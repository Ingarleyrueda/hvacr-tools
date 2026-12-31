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


class TransactionalEmailTests(TestCase):
    def test_provider_requires_verified_sending_domain(self):
        from django.test import override_settings
        from accounts.recovery import ready
        from accounts.email_backend import SENDER_ADDRESS
        settings = dict(IGNICION_RESET_EMAIL_ENABLED=True, EMAIL_BACKEND="accounts.email_backend.ResendEmailBackend",
            IGNICION_RESEND_API_KEY="mock-only", DEFAULT_FROM_EMAIL=f"Ignición <{SENDER_ADDRESS}>")
        with override_settings(**settings, IGNICION_RESEND_DOMAIN_VERIFIED=False):
            self.assertFalse(ready())
        with override_settings(**settings, IGNICION_RESEND_DOMAIN_VERIFIED=True):
            self.assertTrue(ready())

    def test_provider_reset_payload_and_support_reply_to(self):
        import json
        from unittest.mock import patch, MagicMock
        from django.test import override_settings
        from accounts.email_backend import SENDER_ADDRESS
        from accounts.legal import SUPPORT_EMAIL
        User.objects.create_user("account",email="student@example.com",password="old-safe-password")
        with override_settings(IGNICION_RESET_EMAIL_ENABLED=True,
            EMAIL_BACKEND="accounts.email_backend.ResendEmailBackend",
            IGNICION_RESEND_API_KEY="mock-only", IGNICION_RESEND_DOMAIN_VERIFIED=True,
            DEFAULT_FROM_EMAIL=f"Ignición <{SENDER_ADDRESS}>"), patch("accounts.email_backend.build_opener") as opener:
            response=MagicMock()
            response.read.return_value=b'{"id":"mock-id"}'
            opener.return_value.open.return_value.__enter__.return_value=response
            self.assertRedirects(self.client.post(reverse("password_reset"),{"email":"student@example.com"}),
                reverse("password_reset_done"))
            request=opener.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url,"https://api.resend.com/emails")
            body=json.loads(request.data)
            self.assertEqual(body["to"],["student@example.com"])
            self.assertEqual(body["reply_to"],[SUPPORT_EMAIL])
            self.assertIn("https://ignicionhvacr.com/accounts/recuperar/",body["text"])
            self.assertNotIn("mock-only",body["text"])
