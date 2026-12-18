from django.test import TestCase
from django.urls import reverse
from .models import User

class AccountTests(TestCase):
    def test_register_ignores_admin_role(self):
        response = self.client.post(reverse("register"), {
            "username": "driver-test", "email": "driver@example.test",
            "password1": "Local!Test8274", "password2": "Local!Test8274", "role": "ADMIN",
        })
        self.assertRedirects(response, reverse("profile"))
        user = User.objects.get(username="driver-test")
        self.assertEqual(user.role, User.Role.DRIVER)
        self.assertFalse(user.is_staff)
        self.assertTrue(user.check_password("Local!Test8274"))
    def test_profile_requires_login(self):
        self.assertRedirects(self.client.get(reverse("profile")), reverse("login") + "?next=/accounts/profile/")
    def test_driver_cannot_enter_admin(self):
        user = User.objects.create_user(username="driver", password="Local!Test8274")
        self.client.force_login(user)
        self.assertRedirects(self.client.get(reverse("admin:index")), "/admin/login/?next=/admin/", fetch_redirect_response=False)
    def test_operator_even_if_staff_cannot_enter_admin(self):
        user = User.objects.create_user(username="operator", password="Local!Test8274", role=User.Role.OPERATOR, is_staff=True)
        self.client.force_login(user)
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 302)
    def test_superuser_can_manage_parkings(self):
        user = User.objects.create_superuser("admin", password="Local!Test8274")
        self.assertEqual(user.role, User.Role.ADMIN)
        self.client.force_login(user)
        response = self.client.get(reverse("admin:parkings_parking_changelist"))
        self.assertEqual(response.status_code, 200)
