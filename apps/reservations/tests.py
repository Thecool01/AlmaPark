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
        response = self.client.post(reverse("reservations:reserve", args=[self.parking.pk]), {})
        self.assertRedirects(response, reverse("reservations:list"), fetch_redirect_response=False)
        reservation = Reservation.objects.get()
        self.assertEqual(reservation.user, self.driver)
        self.assertEqual(parking_counts([self.parking])[self.parking.pk]["free"], 1)
        self.assertTrue(self.driver.notifications.exists())
        self.client.post(reverse("reservations:cancel", args=[reservation.pk]))
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.CANCELLED)
        self.assertEqual(parking_counts([self.parking])[self.parking.pk]["free"], 2)

    def test_driver_reserves_the_spot_they_pressed(self):
        self.client.force_login(self.driver)
        self.client.post(reverse("reservations:reserve", args=[self.parking.pk]),
                         {"spot_id": self.spot2.pk})
        self.assertEqual(Reservation.objects.get().spot, self.spot2)

    def test_chosen_spot_must_be_free_and_in_this_parking(self):
        self.spot1.is_occupied = True
        self.spot1.save()
        with self.assertRaises(ReservationError):
            reserve_spot(self.driver, self.parking, spot_id=self.spot1.pk)
        other_parking = Parking.objects.create(name="Other", district=self.parking.district, address="B",
                                               latitude=43.2, longitude=76.9)
        foreign = ParkingSpot.objects.create(parking=other_parking, number="1")
        with self.assertRaises(ReservationError):
            reserve_spot(self.driver, self.parking, spot_id=foreign.pk)
        self.assertFalse(Reservation.objects.exists())

    def test_automatic_choice_prefers_regular_spots(self):
        ParkingSpot.objects.create(parking=self.parking, number="0", spot_type="DISABLED")
        reservation = reserve_spot(self.driver, self.parking)
        self.assertEqual(reservation.spot, self.spot1)

    def test_reservation_does_not_change_physical_occupancy(self):
        reserve_spot(self.driver, self.parking)
        self.spot1.refresh_from_db()
        self.assertFalse(self.spot1.is_occupied)

    def test_spot_type_choice(self):
        reservation = reserve_spot(self.driver, self.parking, "EV")
        self.assertEqual(reservation.spot, self.spot2)

    def test_one_active_reservation_per_user(self):
        reserve_spot(self.driver, self.parking)
        with self.assertRaises(ReservationError):
            reserve_spot(self.driver, self.parking)

    def test_no_double_booking(self):
        reserve_spot(self.driver, self.parking)
        reserve_spot(self.other, self.parking)
        third = User.objects.create_user("third", password="Local!Test8274")
        with self.assertRaises(ReservationError):
            reserve_spot(third, self.parking)
        self.assertEqual(len({r.spot_id for r in Reservation.objects.all()}), 2)

    def test_occupied_spot_cannot_be_booked(self):
        ParkingSpot.objects.update(is_occupied=True)
        with self.assertRaises(ReservationError):
            reserve_spot(self.driver, self.parking)

    def test_operator_cannot_reserve(self):
        operator = User.objects.create_user("op", password="Local!Test8274", role=User.Role.OPERATOR)
        with self.assertRaises(ReservationError):
            reserve_spot(operator, self.parking)

    def test_spot_is_held_for_15_minutes(self):
        reservation = reserve_spot(self.driver, self.parking)
        self.assertEqual(reservation.end_time - reservation.start_time, timedelta(minutes=15))

    def test_invalid_spot_id_rejected(self):
        self.client.force_login(self.driver)
        self.client.post(reverse("reservations:reserve", args=[self.parking.pk]), {"spot_id": "abc"})
        self.assertFalse(Reservation.objects.exists())

    def test_no_show_is_cancelled_and_limited(self):
        for _ in range(3):
            reservation = reserve_spot(self.driver, self.parking)
            Reservation.objects.filter(pk=reservation.pk).update(
                start_time=timezone.now() - timedelta(minutes=20), end_time=timezone.now() - timedelta(minutes=5))
            expire_reservations()
            reservation.refresh_from_db()
            self.assertEqual(reservation.status, Reservation.Status.CANCELLED)
        with self.assertRaises(ReservationError):
            reserve_spot(self.driver, self.parking)

    def test_booking_closes_when_someone_else_takes_the_spot(self):
        from apps.parkings.models import StatusReport
        from apps.parkings.services import set_spot_status

        reservation = reserve_spot(self.driver, self.parking, spot_id=self.spot1.pk)
        self.driver.notifications.all().delete()
        set_spot_status(self.spot1, True, StatusReport.Source.OPERATOR, None)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.COMPLETED)
        note = self.driver.notifications.get()
        self.assertIn("#2", note.message)  # nearest free spot is offered

    def test_own_report_closes_booking_quietly(self):
        from apps.parkings.models import StatusReport
        from apps.parkings.services import set_spot_status

        reservation = reserve_spot(self.driver, self.parking, spot_id=self.spot1.pk)
        self.driver.notifications.all().delete()
        set_spot_status(self.spot1, True, StatusReport.Source.DRIVER, self.driver)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.COMPLETED)
        self.assertFalse(self.driver.notifications.exists())

    def test_cannot_cancel_someone_elses_reservation(self):
        reservation = reserve_spot(self.driver, self.parking)
        self.client.force_login(self.other)
        self.client.post(reverse("reservations:cancel", args=[reservation.pk]))
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.ACTIVE)

    def test_expired_reservation_frees_spot(self):
        reservation = reserve_spot(self.driver, self.parking)
        Reservation.objects.filter(pk=reservation.pk).update(
            start_time=timezone.now() - timedelta(hours=2), end_time=timezone.now() - timedelta(minutes=1))
        self.assertEqual(parking_counts([self.parking])[self.parking.pk]["free"], 2)
        self.assertEqual(expire_reservations(), 1)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.CANCELLED)
        reserve_spot(self.driver, self.parking)  # can book again

    def test_arrive_marks_spot_occupied(self):
        reservation = reserve_spot(self.driver, self.parking)
        self.client.force_login(self.driver)
        self.client.post(reverse("reservations:arrive", args=[reservation.pk]))
        reservation.refresh_from_db()
        reservation.spot.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.COMPLETED)
        self.assertTrue(reservation.spot.is_occupied)
