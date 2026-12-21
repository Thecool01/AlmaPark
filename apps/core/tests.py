from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User


class CoreTests(TestCase):
    def test_home_has_map(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, "AlmaPark")
        self.assertContains(response, 'id="map"')

    def test_health(self):
        self.assertEqual(self.client.get(reverse("health")).json()["status"], "ok")

    def test_russian_home(self):
        response = self.client.get(reverse("home"), HTTP_ACCEPT_LANGUAGE="ru")
        self.assertContains(response, "Недавние парковки")

    def test_kazakh_home(self):
        response = self.client.get(reverse("home"), HTTP_ACCEPT_LANGUAGE="kk")
        self.assertContains(response, "Соңғы тұрақтар")

    def test_language_switch(self):
        response = self.client.post(reverse("set_language"), {"language": "ru", "next": "/"})
        self.assertRedirects(response, "/")
        self.assertContains(self.client.get("/"), "Недавние парковки")

    def test_user_preferred_language_is_used(self):
        user = User.objects.create_user("kz", password="Local!Test8274", preferred_language="kk")
        self.client.force_login(user)
        self.assertContains(self.client.get("/"), "Соңғы тұрақтар")

    def test_security_headers(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["Referrer-Policy"], "strict-origin-when-cross-origin")

    def test_custom_404(self):
        self.assertEqual(self.client.get("/no-such-page/").status_code, 404)
