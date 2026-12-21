from django.test import TestCase
from django.urls import reverse

from .models import User


class AccountTests(TestCase):
    def test_register_ignores_admin_role(self):
        response = self.client.post(reverse("register"), {
            "username": "driver-test", "email": "driver@example.test", "preferred_language": "ru",
            "password1": "Local!Test8274", "password2": "Local!Test8274", "role": "ADMIN",
        })
        self.assertRedirects(response, reverse("profile"), fetch_redirect_response=False)
        user = User.objects.get(username="driver-test")
        self.assertEqual(user.role, User.Role.DRIVER)
        self.assertEqual(user.preferred_language, "ru")
        self.assertFalse(user.is_staff)
        self.assertTrue(user.check_password("Local!Test8274"))

    def test_register_rejects_duplicate_email(self):
        User.objects.create_user("first", "same@example.test", "Local!Test8274")
        response = self.client.post(reverse("register"), {
            "username": "second", "email": "SAME@example.test", "preferred_language": "en",
            "password1": "Local!Test8274", "password2": "Local!Test8274"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="second").exists())

    def test_profile_requires_login(self):
        self.assertRedirects(self.client.get(reverse("profile")), reverse("login") + "?next=/accounts/profile/")

    def test_profile_saves_language(self):
        user = User.objects.create_user(username="driver", password="Local!Test8274")
        self.client.force_login(user)
        response = self.client.post(reverse("profile"), {"first_name": "A", "last_name": "B",
                                                         "email": "a@example.test", "preferred_language": "kk"})
        self.assertRedirects(response, reverse("profile"), fetch_redirect_response=False)
        user.refresh_from_db()
        self.assertEqual(user.preferred_language, "kk")
        self.assertEqual(response.cookies["django_language"].value, "kk")

    def test_driver_cannot_enter_admin(self):
        user = User.objects.create_user(username="driver", password="Local!Test8274")
        self.client.force_login(user)
        self.assertRedirects(self.client.get(reverse("admin:index")), "/admin/login/?next=/admin/",
                             fetch_redirect_response=False)

    def test_operator_never_gets_staff_rights(self):
        user = User.objects.create_user(username="operator", password="Local!Test8274",
                                        role=User.Role.OPERATOR, is_staff=True, is_superuser=True)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)

    def test_superuser_can_manage_parkings(self):
        user = User.objects.create_superuser("admin", password="Local!Test8274")
        self.assertEqual(user.role, User.Role.ADMIN)
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("admin:parkings_parking_changelist")).status_code, 200)

    def test_admin_role_without_superuser_can_manage_reviews(self):
        user = User.objects.create_user("moderator", password="Local!Test8274", role=User.Role.ADMIN)
        self.assertTrue(user.is_staff)
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("admin:engagement_review_changelist")).status_code, 200)
