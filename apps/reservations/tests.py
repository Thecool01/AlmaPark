from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.parkings.models import District, Parking, ParkingSpot
from apps.parkings.services import parking_counts

from .models import Reservation
from .services import ReservationError, expire_reservations, reserve_spot


class ReservationTests(TestCase):
    def setUp(self):
        district = District.objects.create(name="Bostandyk")
        self.parking = Parking.objects.create(name="Mall", district=district, address="A", latitude=43.2,
                                              longitude=76.9)
        self.spot1 = ParkingSpot.objects.create(parking=self.parking, number="1")
        self.spot2 = ParkingSpot.objects.create(parking=self.parking, number="2", spot_type="EV")
        self.driver = User.objects.create_user("driver", password="Local!Test8274")
        self.other = User.objects.create_user("other", password="Local!Test8274")

    def test_reserve_and_cancel(self):
        self.client.force_login(self.driver)
        response = self.client.post(reverse("reservations:reserve", args=[self.parking.pk]), {"hours": 2})
        self.assertRedirects(response, reverse("reservations:list"), fetch_redirect_response=False)
        reservation = Reservation.objects.get()
        self.assertEqual(reservation.user, self.driver)
        self.assertEqual(parking_counts([self.parking])[self.parking.pk]["free"], 1)
        self.assertTrue(self.driver.notifications.exists())
        self.client.post(reverse("reservations:cancel", args=[reservation.pk]))
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.CANCELLED)
        self.assertEqual(parking_counts([self.parking])[self.parking.pk]["free"], 2)

    def test_reservation_does_not_change_physical_occupancy(self):
        reserve_spot(self.driver, self.parking, 1)
        self.spot1.refresh_from_db()
        self.assertFalse(self.spot1.is_occupied)

    def test_spot_type_choice(self):
        reservation = reserve_spot(self.driver, self.parking, 1, "EV")
        self.assertEqual(reservation.spot, self.spot2)

    def test_one_active_reservation_per_user(self):
        reserve_spot(self.driver, self.parking, 1)
        with self.assertRaises(ReservationError):
            reserve_spot(self.driver, self.parking, 1)

    def test_no_double_booking(self):
        reserve_spot(self.driver, self.parking, 1)
        reserve_spot(self.other, self.parking, 1)
        third = User.objects.create_user("third", password="Local!Test8274")
        with self.assertRaises(ReservationError):
            reserve_spot(third, self.parking, 1)
        self.assertEqual(len({r.spot_id for r in Reservation.objects.all()}), 2)

    def test_occupied_spot_cannot_be_booked(self):
        ParkingSpot.objects.update(is_occupied=True)
        with self.assertRaises(ReservationError):
            reserve_spot(self.driver, self.parking, 1)

    def test_operator_cannot_reserve(self):
        operator = User.objects.create_user("op", password="Local!Test8274", role=User.Role.OPERATOR)
        with self.assertRaises(ReservationError):
            reserve_spot(operator, self.parking, 1)

    def test_invalid_duration_rejected(self):
        self.client.force_login(self.driver)
        self.client.post(reverse("reservations:reserve", args=[self.parking.pk]), {"hours": 10})
        self.assertFalse(Reservation.objects.exists())

    def test_cannot_cancel_someone_elses_reservation(self):
        reservation = reserve_spot(self.driver, self.parking, 1)
        self.client.force_login(self.other)
        self.client.post(reverse("reservations:cancel", args=[reservation.pk]))
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.ACTIVE)

    def test_expired_reservation_frees_spot(self):
        reservation = reserve_spot(self.driver, self.parking, 1)
        Reservation.objects.filter(pk=reservation.pk).update(
            start_time=timezone.now() - timedelta(hours=2), end_time=timezone.now() - timedelta(minutes=1))
        self.assertEqual(parking_counts([self.parking])[self.parking.pk]["free"], 2)
        self.assertEqual(expire_reservations(), 1)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.COMPLETED)
        reserve_spot(self.driver, self.parking, 1)  # can book again

    def test_arrive_marks_spot_occupied(self):
        reservation = reserve_spot(self.driver, self.parking, 1)
        self.client.force_login(self.driver)
        self.client.post(reverse("reservations:arrive", args=[reservation.pk]))
        reservation.refresh_from_db()
        reservation.spot.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.COMPLETED)
        self.assertTrue(reservation.spot.is_occupied)
