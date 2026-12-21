from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.parkings.models import District, Parking, ParkingSpot

from .models import OccupancySnapshot
from .occupancy import expected_occupancy
from .services import forecast, hourly_profile, take_snapshot


class AnalyticsTests(TestCase):
    def setUp(self):
        district = District.objects.create(name="Medeu")
        self.parking = Parking.objects.create(name="BC", district=district, address="A", latitude=43.2,
                                              longitude=76.9, parking_type="BUSINESS")
        ParkingSpot.objects.bulk_create(ParkingSpot(parking=self.parking, number=str(i), is_occupied=i <= 3)
                                        for i in range(1, 11))

    def test_snapshot(self):
        snap = take_snapshot(self.parking)
        self.assertEqual((snap.free_spots, snap.total_spots), (7, 10))

    def test_hourly_profile_and_forecast(self):
        now = timezone.now()
        for h in range(1, 49):
            OccupancySnapshot.objects.create(parking=self.parking, timestamp=now - timedelta(hours=h),
                                             free_spots=2, total_spots=10)
        profile = hourly_profile(self.parking)
        self.assertEqual(len(profile), 24)
        self.assertTrue(all(v == 80 for v in profile))
        result = forecast(self.parking)
        self.assertTrue(result["has_data"])
        self.assertEqual(len(result["upcoming"]), 3)

    def test_occupancy_model(self):
        self.assertGreater(expected_occupancy("BUSINESS", 10, 1), expected_occupancy("BUSINESS", 10, 6))
        self.assertGreater(expected_occupancy("MALL", 19, 5), expected_occupancy("MALL", 7, 5))

    def test_dashboard_is_public(self):
        response = self.client.get(reverse("analytics:dashboard"), {"parking": self.parking.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["selected"], self.parking)
        self.assertEqual(response.context["free_spots"], 7)

    def test_dashboard_bad_parameter(self):
        self.assertEqual(self.client.get(reverse("analytics:dashboard"), {"parking": "x"}).status_code, 200)
