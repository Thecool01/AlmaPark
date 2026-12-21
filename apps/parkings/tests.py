from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.engagement.models import Favorite, Notification

from .models import District, Parking, ParkingSpot, StatusReport
from .services import ReportRejected, parking_counts, set_spot_status


class SeedAndSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0, days=1, password="Local!Test8274", stdout=StringIO())

    def test_seed_is_idempotent(self):
        call_command("seed_demo", verbosity=0, days=1, password="Local!Test8274", stdout=StringIO())
        self.assertEqual(Parking.objects.count(), 35)
        self.assertEqual(District.objects.count(), 8)
        self.assertEqual(User.objects.filter(username="operator", role=User.Role.OPERATOR).count(), 1)
        self.assertEqual(Parking.objects.filter(operator__username="operator").count(), 3)
        self.assertEqual(Parking.objects.filter(operator__username="operator2").count(), 2)

    def test_search_by_name_and_address(self):
        response = self.client.get(reverse("parkings:list"), {"q": "Esentai"})
        self.assertContains(response, "Esentai Mall")
        self.assertNotContains(response, "Green Bazaar")
        self.assertContains(self.client.get(reverse("parkings:list"), {"q": "Kazybek"}), "KBTU")

    def test_search_by_district(self):
        response = self.client.get(reverse("parkings:list"), {"q": "Medeu"})
        self.assertEqual(list(response.context["districts"].values_list("name", flat=True)), ["Medeu"])
        self.assertContains(response, "Dostyk Plaza")

    def test_filters(self):
        response = self.client.get(reverse("parkings:list"), {"parking_type": "BUSINESS", "max_price": 450})
        names = {p.name for p in response.context["parkings"]}
        self.assertEqual(names, {"KBTU — Kazybek Bi St (zone 2006)", "KBTU — Abylai Khan Ave (zone 2006)",
                                 "Almaty Towers — business centre parking", "Nurly Tau — business centre parking",
                                 "Nurly Tau — Urban parking (Al-Farabi)", "Nurly Tau — Almaty Parking zone 4801"})

    def test_invalid_filter_is_ignored(self):
        self.assertEqual(self.client.get(reverse("parkings:list"), {"max_price": "abc"}).status_code, 200)

    def test_detail(self):
        parking = Parking.objects.get(name="KBTU — Kazybek Bi St (zone 2006)")
        self.assertContains(self.client.get(parking.get_absolute_url()), "Kazybek Bi")

    def test_api_parkings(self):
        data = self.client.get(reverse("api:parkings"), {"district": District.objects.get(name="Almaly").pk}).json()
        self.assertTrue(data["count"] > 0)
        self.assertTrue(all(p["district"] == "Almaly" for p in data["parkings"]))
        self.assertIn("free", data["parkings"][0])

    def test_api_parking_detail(self):
        parking = Parking.objects.get(name="KBTU — Kazybek Bi St (zone 2006)")
        data = self.client.get(reverse("api:parking", args=[parking.pk])).json()
        self.assertEqual(len(data["spots"]), 50)

    def test_api_is_read_only(self):
        self.assertEqual(self.client.post(reverse("api:parkings")).status_code, 405)

    def test_simulator_runs(self):
        call_command("simulate", ticks=2, interval=0, snapshot_every=1, verbosity=0, stdout=StringIO())
        self.assertTrue(StatusReport.objects.filter(source=StatusReport.Source.SIMULATOR).exists())


class StatusReportTests(TestCase):
    def setUp(self):
        district = District.objects.create(name="Almaly")
        self.operator = User.objects.create_user("op", password="Local!Test8274", role=User.Role.OPERATOR)
        self.other_operator = User.objects.create_user("op2", password="Local!Test8274", role=User.Role.OPERATOR)
        self.driver = User.objects.create_user("driver", password="Local!Test8274")
        self.parking = Parking.objects.create(name="Test", district=district, address="A", latitude=43.2,
                                              longitude=76.9, operator=self.operator)
        self.spot = ParkingSpot.objects.create(parking=self.parking, number="1", is_occupied=True)

    def test_driver_report_gives_points_and_notifies_favorites(self):
        fan = User.objects.create_user("fan", password="Local!Test8274", preferred_language="ru")
        Favorite.objects.create(user=fan, parking=self.parking)
        self.client.force_login(self.driver)
        self.client.post(reverse("parkings:report", args=[self.spot.pk]), {"status": "free"})
        self.spot.refresh_from_db()
        self.driver.refresh_from_db()
        self.assertFalse(self.spot.is_occupied)
        self.assertEqual(self.driver.points, 5)
        self.assertEqual(StatusReport.objects.get().source, StatusReport.Source.DRIVER)
        self.assertIn("Test", Notification.objects.get(user=fan).message)

    def test_report_spam_is_rejected(self):
        set_spot_status(self.spot, False, StatusReport.Source.DRIVER, self.driver)
        with self.assertRaises(ReportRejected):
            set_spot_status(self.spot, True, StatusReport.Source.DRIVER, self.driver)

    def test_report_requires_login_and_post(self):
        url = reverse("parkings:report", args=[self.spot.pk])
        self.assertEqual(self.client.post(url, {"status": "free"}).status_code, 302)
        self.client.force_login(self.driver)
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_operator_report_is_logged_as_operator(self):
        self.client.force_login(self.operator)
        self.client.post(reverse("parkings:report", args=[self.spot.pk]), {"status": "free"})
        self.assertEqual(StatusReport.objects.get().source, StatusReport.Source.OPERATOR)

    def test_foreign_operator_cannot_report(self):
        self.client.force_login(self.other_operator)
        response = self.client.post(reverse("parkings:report", args=[self.spot.pk]), {"status": "free"})
        self.assertEqual(response.status_code, 403)

    def test_open_redirect_is_blocked(self):
        self.client.force_login(self.driver)
        response = self.client.post(reverse("parkings:report", args=[self.spot.pk]),
                                    {"status": "free", "next": "https://evil.example/"})
        self.assertRedirects(response, self.parking.get_absolute_url(), fetch_redirect_response=False)


class OperatorCabinetTests(TestCase):
    def setUp(self):
        district = District.objects.create(name="Medeu")
        self.operator = User.objects.create_user("op", password="Local!Test8274", role=User.Role.OPERATOR)
        self.other = User.objects.create_user("op2", password="Local!Test8274", role=User.Role.OPERATOR)
        self.parking = Parking.objects.create(name="Own", district=district, address="A", latitude=43.2,
                                              longitude=76.9, operator=self.operator, price_per_hour=100)
        self.foreign = Parking.objects.create(name="Foreign", district=district, address="B", latitude=43.2,
                                              longitude=76.9, operator=self.other)
        ParkingSpot.objects.bulk_create(ParkingSpot(parking=self.parking, number=str(i)) for i in range(1, 11))

    def test_dashboard_shows_only_own_parkings(self):
        self.client.force_login(self.operator)
        response = self.client.get(reverse("operator:dashboard"))
        self.assertEqual([p.name for p in response.context["parkings"]], ["Own"])
        self.assertContains(response, reverse("operator:parking", args=[self.parking.pk]))
        self.assertNotContains(response, reverse("operator:parking", args=[self.foreign.pk]))

    def test_operator_cannot_edit_foreign_parking(self):
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(reverse("operator:parking", args=[self.foreign.pk])).status_code, 403)
        response = self.client.post(reverse("operator:set_free", args=[self.foreign.pk]), {"free": 0})
        self.assertEqual(response.status_code, 403)

    def test_driver_cannot_open_cabinet(self):
        driver = User.objects.create_user("driver", password="Local!Test8274")
        self.client.force_login(driver)
        self.assertEqual(self.client.get(reverse("operator:dashboard")).status_code, 403)

    def test_set_free_count(self):
        self.client.force_login(self.operator)
        self.client.post(reverse("operator:set_free", args=[self.parking.pk]), {"free": 3})
        self.assertEqual(parking_counts([self.parking])[self.parking.pk]["free"], 3)
        self.assertEqual(StatusReport.objects.filter(source=StatusReport.Source.OPERATOR).count(), 7)

    def test_set_free_validates_input(self):
        self.client.force_login(self.operator)
        self.client.post(reverse("operator:set_free", args=[self.parking.pk]), {"free": "-5"})
        self.assertEqual(parking_counts([self.parking])[self.parking.pk]["free"], 10)

    def test_edit_price_and_add_spots(self):
        self.client.force_login(self.operator)
        self.client.post(reverse("operator:parking", args=[self.parking.pk]),
                         {"price_per_hour": "250", "opening_hours": "09:00-21:00"})
        self.client.post(reverse("operator:add_spots", args=[self.parking.pk]), {"count": 2, "spot_type": "EV"})
        self.parking.refresh_from_db()
        self.assertEqual(self.parking.price_per_hour, 250)
        self.assertEqual(self.parking.spots.count(), 12)
        self.assertTrue(self.parking.spots.filter(number="12", spot_type="EV").exists())


class MapAndSearchUxTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0, days=1, password="Local!Test8274", stdout=StringIO())

    def test_covered_filter_uses_names_without_new_fields(self):
        data = self.client.get(reverse("api:parkings"), {"covered": "on"}).json()
        names = {p["name"] for p in data["parkings"]}
        self.assertIn("Esentai Mall — covered parking (Esentai complex)", names)
        self.assertIn("Dostyk Plaza — underground parking", names)
        self.assertIn("Panfilov Park — covered garage (Valikhanov 49)", names)
        self.assertNotIn("Dostyk Plaza — outdoor/rooftop parking", names)
        self.assertEqual(len(names), 8)
        self.assertTrue(all(p["covered"] for p in data["parkings"]))

    def test_recent_parkings_on_home(self):
        parking = Parking.objects.get(name="KBTU — Kazybek Bi St (zone 2006)")
        self.assertNotIn(parking, self.client.get(reverse("home")).context["recent"])
        self.client.get(parking.get_absolute_url())
        self.assertEqual(self.client.get(reverse("home")).context["recent"][0], parking)

    def test_recent_includes_reserved_parking(self):
        from apps.reservations.services import reserve_spot

        driver = User.objects.get(username="driver")
        parking = Parking.objects.get(name="Medeu — sports complex parking")
        reserve_spot(driver, parking, 1)
        self.client.force_login(driver)
        self.assertIn(parking, self.client.get(reverse("home")).context["recent"])

    def test_driver_search_page_is_empty_until_search(self):
        self.assertEqual(self.client.get(reverse("parkings:list")).context["parkings"], [])
        self.assertTrue(self.client.get(reverse("parkings:list"), {"q": "MEGA"}).context["parkings"])

    def test_operator_sees_all_parkings(self):
        self.client.force_login(User.objects.get(username="operator"))
        response = self.client.get(reverse("operator:dashboard"))
        self.assertEqual(len(response.context["all_parkings"]), 35)
        self.assertEqual(len(response.context["parkings"]), 3)
        self.assertEqual(len(self.client.get(reverse("parkings:list")).context["parkings"]), 35)
