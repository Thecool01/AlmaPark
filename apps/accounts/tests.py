from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from .models import User


class AccountTests(TestCase):
    def test_admin_view_site_opens_current_map(self):
        self.client.force_login(User.objects.create_user("manager", role=User.Role.ADMIN))
        dashboard = self.client.get(reverse("admin:index"))
        page = self.client.get(dashboard.context["site_url"])
        self.assertTemplateUsed(page, "core/driver.html")
        for route in ("admin:index", "operator:dashboard", "analytics:dashboard"):
            self.assertContains(page, reverse(route))
        self.assertNotContains(page, 'data-section="bookings"')

    def test_admin_dashboard_links_and_permissions(self):
        admin = User.objects.create_user("manager", role=User.Role.ADMIN)
        operator = User.objects.create_user("agent", role=User.Role.OPERATOR)
        self.client.force_login(admin)
        page = self.client.get(reverse("admin:index"))
        self.assertEqual(page.context["metrics"]["users"]["count"], 2)
        self.assertEqual(len(page.context["metrics"]), 4)
        for app in page.context["app_list"]:
            for model in app["models"]:
                self.assertContains(page, model["admin_url"])
                self.assertContains(page, model["add_url"])
        self.client.force_login(operator)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)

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


class LoginTests(TestCase):
    def setUp(self):
        cache.clear()
        self.password = "Local!Test8274"
        self.driver = User.objects.create_user("driver", password=self.password)
        self.operator = User.objects.create_user("operator", password=self.password, role=User.Role.OPERATOR)
        self.admin = User.objects.create_superuser("admin", password=self.password)

    def login(self, username, password=None, **extra):
        return self.client.post(reverse("login") + extra.get("query", ""),
                                {"username": username, "password": password or self.password})

    def test_each_role_lands_on_its_page(self):
        self.assertRedirects(self.login("driver"), reverse("home"), fetch_redirect_response=False)
        self.client.logout()
        self.assertRedirects(self.login("operator"), reverse("operator:dashboard"), fetch_redirect_response=False)
        self.client.logout()
        self.assertRedirects(self.login("admin"), reverse("admin:index"), fetch_redirect_response=False)

    def test_next_parameter_wins(self):
        response = self.login("driver", query="?next=/reservations/")
        self.assertRedirects(response, "/reservations/", fetch_redirect_response=False)

    def test_external_next_is_ignored(self):
        response = self.login("driver", query="?next=https://evil.example/")
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)

    def test_wrong_password(self):
        response = self.login("driver", "wrong-password")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_lock_after_five_failures(self):
        for _ in range(5):
            self.login("driver", "wrong-password")
        response = self.login("driver")  # correct password, but locked
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Too many failed attempts")
        self.assertNotIn("_auth_user_id", self.client.session)
        cache.clear()
        self.assertEqual(self.login("driver").status_code, 302)

    def test_logout_requires_post(self):
        self.client.force_login(self.driver)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.client.post(reverse("logout"))
        self.assertRedirects(self.client.get(reverse("profile")), reverse("login") + "?next=/accounts/profile/")

    def test_operator_has_no_reservations_page(self):
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(reverse("reservations:list")).status_code, 403)
