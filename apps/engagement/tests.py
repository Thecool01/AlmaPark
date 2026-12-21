from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.parkings.models import District, Parking

from .models import Favorite, Notification, Review


class EngagementTests(TestCase):
    def setUp(self):
        district = District.objects.create(name="Almaly")
        self.parking = Parking.objects.create(name="KBTU", district=district, address="Tole Bi 59",
                                              latitude=43.25, longitude=76.94)
        self.driver = User.objects.create_user("driver", password="Local!Test8274")

    def test_review_once_per_parking(self):
        self.client.force_login(self.driver)
        url = reverse("engagement:review", args=[self.parking.pk])
        self.client.post(url, {"rating": 5, "comment": "Great"})
        self.client.post(url, {"rating": 3, "comment": "Changed my mind"})
        review = Review.objects.get()
        self.assertEqual(review.rating, 3)
        self.assertEqual(self.parking.average_rating, 3)

    def test_review_rating_is_validated(self):
        self.client.force_login(self.driver)
        self.client.post(reverse("engagement:review", args=[self.parking.pk]), {"rating": 9})
        self.assertFalse(Review.objects.exists())

    def test_review_comment_is_escaped(self):
        self.client.force_login(self.driver)
        self.client.post(reverse("engagement:review", args=[self.parking.pk]),
                         {"rating": 4, "comment": "<script>alert(1)</script>"})
        response = self.client.get(self.parking.get_absolute_url())
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "&lt;script&gt;")

    def test_operator_cannot_review(self):
        operator = User.objects.create_user("op", password="Local!Test8274", role=User.Role.OPERATOR)
        self.client.force_login(operator)
        response = self.client.post(reverse("engagement:review", args=[self.parking.pk]), {"rating": 5})
        self.assertEqual(response.status_code, 403)

    def test_toggle_favorite(self):
        self.client.force_login(self.driver)
        url = reverse("engagement:favorite", args=[self.parking.pk])
        self.client.post(url)
        self.assertTrue(Favorite.objects.filter(user=self.driver).exists())
        self.assertContains(self.client.get(reverse("engagement:favorites")), "KBTU")
        self.client.post(url)
        self.assertFalse(Favorite.objects.exists())

    def test_notifications_are_private(self):
        other = User.objects.create_user("other", password="Local!Test8274")
        Notification.objects.create(user=other, message="Secret for other")
        Notification.objects.create(user=self.driver, message="Hello driver")
        self.client.force_login(self.driver)
        response = self.client.get(reverse("engagement:notifications"))
        self.assertContains(response, "Hello driver")
        self.assertNotContains(response, "Secret for other")
        self.client.post(reverse("engagement:mark_read"))
        self.assertFalse(self.driver.notifications.filter(is_read=False).exists())

    def test_csrf_is_enforced(self):
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.driver)
        response = client.post(reverse("engagement:favorite", args=[self.parking.pk]))
        self.assertEqual(response.status_code, 403)
