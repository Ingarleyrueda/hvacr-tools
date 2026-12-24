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
