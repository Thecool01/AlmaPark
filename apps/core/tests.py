from django.test import TestCase
from django.urls import reverse

class CoreTests(TestCase):
    def test_home(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, "AlmaPark")
    def test_health(self):
        response = self.client.get(reverse("health"))
        self.assertEqual(response.json()["status"], "ok")
    def test_russian_home(self):
        response = self.client.get(reverse("home"), HTTP_ACCEPT_LANGUAGE="ru")
        self.assertContains(response, "Найдите парковочное место.")
    def test_kazakh_home(self):
        response = self.client.get(reverse("home"), HTTP_ACCEPT_LANGUAGE="kk")
        self.assertContains(response, "Көлік қоятын орынды табыңыз.")
    def test_language_switch(self):
        response = self.client.post(reverse("set_language"), {"language": "ru", "next": "/"})
        self.assertRedirects(response, "/")
        self.assertContains(self.client.get("/"), "Найдите парковочное место.")
