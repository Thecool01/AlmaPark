from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from .models import District, Parking, ParkingSpot

class ParkingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
    def test_seed_is_idempotent(self):
        call_command("seed_demo", verbosity=0)
        self.assertEqual(Parking.objects.count(), 3)
        self.assertEqual(ParkingSpot.objects.count(), 24)
    def test_search_by_district(self):
        response = self.client.get(reverse("parkings:list"), {"q": "Medeu"})
        self.assertContains(response, "Demo Central Parking")
        self.assertNotContains(response, "Demo West Parking")
        self.assertEqual(list(response.context["districts"].values_list("name", flat=True)), ["Medeu"])
    def test_search_by_name(self):
        self.assertContains(self.client.get(reverse("parkings:list"), {"q": "West"}), "Demo West Parking")
    def test_detail(self):
        parking = Parking.objects.first()
        self.assertContains(self.client.get(reverse("parkings:detail", args=[parking.pk])), "A01")
