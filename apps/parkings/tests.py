from io import StringIO
from secrets import token_urlsafe

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.engagement.models import Favorite, Notification

from .models import District, Parking, ParkingSpot, StatusReport
from .services import ReportRejected, parking_counts, set_spot_status


class SeedAndSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.demo_password = token_urlsafe()
        call_command("seed_demo", verbosity=0, days=1, password=cls.demo_password, stdout=StringIO())

    def test_driver_map_and_photo_keys(self):
        self.client.force_login(User.objects.get(username="driver"))
        response = self.client.get(reverse("home"))
        self.assertTemplateUsed(response, "core/driver.html")
        self.assertContains(response, reverse("engagement:favorites"))
        for field in response.context["filters"].fields:
            self.assertContains(response, f'name="{field}"')
        photos = response.context["photos"]
        self.assertEqual(set(photos), set(Parking.objects.values_list("name", flat=True)))
        self.assertEqual(len({p["key"] for p in photos.values()}), len(photos))
        self.assertEqual(photos[Parking.objects.get(name__startswith="KBTU — Kazybek").name]["key"], "KBTU-1")

    def test_panel_and_direct_detail_share_actions(self):
        parking = Parking.objects.filter(name__startswith="KBTU").first()
        url = parking.get_absolute_url()
        guest = self.client.get(url, {"panel": 1})
        self.assertNotContains(guest, 'id="reserve-form"')
        self.assertNotContains(guest, "<html")
        self.client.force_login(User.objects.get(username="driver"))
        for params in ({}, {"panel": 1}):
            response = self.client.get(url, params)
            self.assertContains(response, 'id="spots"')
            self.assertContains(response, 'name="csrfmiddlewaretoken"')
            for route in ("reservations:reserve", "engagement:review", "engagement:favorite"):
                self.assertContains(response, reverse(route, args=[parking.pk]))

    def test_map_favorite_json_and_regular_redirect(self):
        driver = User.objects.get(username="driver")
        self.client.force_login(driver)
        parking = Parking.objects.exclude(favorited_by__user=driver).first()
        url = reverse("engagement:favorite", args=[parking.pk])
        self.assertIn("♥", self.client.post(url, HTTP_ACCEPT="application/json").json()["label"])
        self.assertTrue(Favorite.objects.filter(user=driver, parking=parking).exists())
        self.assertRedirects(self.client.post(url), parking.get_absolute_url())

    def test_driver_sections_and_profile(self):
        driver = User.objects.get(username="driver")
        self.client.force_login(driver)
        home = self.client.get(reverse("home"))
        for section, route in (("favorites", "engagement:favorites"), ("bookings", "reservations:list"),
                               ("notifications", "engagement:notifications")):
            self.assertContains(home, f'data-section="{section}"')
            self.assertContains(self.client.get(reverse(route)), f'data-content="{section}"')
        self.assertContains(home, 'data-section="search"')
        self.assertNotContains(home, 'data-section="profile"')
        self.assertContains(self.client.get(reverse("profile")), "?section=favorites")

    def test_mobile_map_shares_driver_form_and_navigation(self):
        for username in (None, "admin", "operator", "operator2", "driver", "aigerim", "nurlan", "dana"):
            with self.subTest(username=username):
                user = User.objects.get(username=username) if username else None
                if user:
                    self.client.force_login(user)
                response = self.client.get(reverse("home"))
                self.assertTemplateUsed(response, "core/driver.html")
                for marker in ('id="mobile-menu"', 'id="sheet-handle"', 'form="map-filters"',
                               'name="q"', 'id="map"'):
                    self.assertContains(response, marker, count=1)
                for marker in ('class="menu-mobile menu-user"', 'class="menu-mobile menu-exit"'):
                    self.assertContains(response, marker, count=int(bool(user)))
                self.assertContains(response, 'data-section="bookings"', count=int(bool(user and user.is_driver)))
                if user and user.is_operator:
                    cabinet = self.client.get(reverse("operator:dashboard"))
                    self.assertContains(cabinet, f'href="{reverse("home")}"')
                    self.assertContains(response, reverse("operator:dashboard"))
                    self.assertContains(response, reverse("analytics:dashboard"))
                    self.assertNotContains(response, reverse("admin:index"))

    def test_building_photos_and_credits(self):
        from django.contrib.staticfiles import finders

        photos = self.client.get(reverse("home")).context["photos"]
        for photo in photos.values():
            if photo["credit"]:
                self.assertTrue(finders.find(photo["url"].removeprefix("/static/")))
                self.assertTrue(photo["credit"]["source"].startswith("https://commons.wikimedia.org/"))
                self.assertTrue(photo["credit"]["terms"].startswith("https://creativecommons.org/"))
        kbtu = [p for p in photos.values() if p["key"].startswith("KBTU-")]
        self.assertTrue(all(p["url"] and (p["credit"] or p["key"] in p["url"]) for p in kbtu))

    def test_operator_dashboard_scope_and_write_permissions(self):
        for username, expected in [("operator", 3), ("operator2", 2)]:
            user = User.objects.get(username=username)
            self.client.force_login(user)
            response = self.client.get(reverse("operator:dashboard"))
            self.assertTemplateUsed(response, "operator/dashboard.html")
            self.assertEqual(len(response.context["parkings"]), expected)
            self.assertEqual(response.context["counts"]["total"], ParkingSpot.objects.filter(
                parking__operator=user).count())
            for parking in Parking.objects.filter(operator__isnull=False):
                manage = reverse("operator:parking", args=[parking.pk])
                if parking.operator_id == user.pk:
                    self.assertContains(response, manage)
                    self.assertEqual(self.client.get(manage).status_code, 200)
                    continue
                self.assertNotContains(response, manage)
                self.assertEqual(self.client.get(manage).status_code, 403)
                for action, data in [
                    (manage, {"price_per_hour": 1, "opening_hours": "24/7"}),
                    (reverse("operator:capacity", args=[parking.pk]), {"total": 1, "ev": 0, "disabled": 0}),
                    (reverse("operator:set_free", args=[parking.pk]), {"free": 0}),
                    (reverse("parkings:report", args=[parking.spots.first().pk]), {"status": "occupied"}),
                ]:
                    self.assertEqual(self.client.post(action, data, HTTP_ACCEPT="application/json").status_code, 403)

    @override_settings(DEBUG=True, DEMO_PASSWORD="")
    def test_seed_output_omits_credentials(self):
        output = StringIO()
        call_command("seed_demo", days=1, stdout=output)
        self.assertNotIn("password", output.getvalue().lower())

    def test_demo_login_access_and_logout(self):
        for username in ("admin", "operator", "operator2", "driver", "aigerim", "nurlan", "dana"):
            with self.subTest(username=username):
                target = "home"
                if username == "admin":
                    target = "admin:index"
                elif username in ("operator", "operator2"):
                    target = "operator:dashboard"
                response = self.client.post(reverse("login"), {
                    "username": username, "password": self.demo_password,
                })
                self.assertRedirects(response, reverse(target))
                self.assertEqual(self.client.get(reverse("profile")).status_code, 200)
                if username == "admin":
                    for model in ("accounts_user", "parkings_parking"):
                        self.assertEqual(self.client.get(reverse(f"admin:{model}_changelist")).status_code, 200)
                    edit = reverse("admin:accounts_user_change", args=[User.objects.get(username="driver").pk])
                    self.assertContains(self.client.get(edit), 'name="role"')
                else:
                    self.assertRedirects(self.client.get("/admin/"), "/admin/login/?next=/admin/",
                                         fetch_redirect_response=False)
                if target == "home":
                    self.assertEqual(self.client.get("/operator/").status_code, 403)
                    for route in ("reservations:list", "engagement:favorites", "engagement:notifications"):
                        self.assertEqual(self.client.get(reverse(route)).status_code, 200)
                    parking = Parking.objects.first()
                    review = reverse("engagement:review", args=[parking.pk])
                    self.assertRedirects(self.client.post(review, {"rating": 4, "comment": "OK"}),
                                         parking.get_absolute_url())
                    self.assertTrue(parking.reviews.filter(user__username=username, rating=4).exists())
                self.client.post(reverse("logout"))
                self.assertNotIn("_auth_user_id", self.client.session)

    def test_guest_protected_actions_require_login(self):
        parking = Parking.objects.first()
        for route in ("reservations:reserve", "engagement:favorite", "engagement:review"):
            url = reverse(route, args=[parking.pk])
            self.assertRedirects(self.client.post(url), f"{reverse('login')}?next={url}",
                                 fetch_redirect_response=False)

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

    def test_operator_history_excludes_other_parking(self):
        from datetime import timedelta
        from django.utils import timezone
        from apps.analytics.models import OccupancySnapshot

        self.client.force_login(self.operator)
        for parking, free in [(self.parking, 7), (self.foreign, 0)]:
            OccupancySnapshot.objects.create(parking=parking, timestamp=timezone.now() - timedelta(hours=1),
                                             free_spots=free, total_spots=10)
            StatusReport.objects.create(spot=parking.spots.first() or parking.spots.create(number="1"),
                                        is_occupied=True, source=StatusReport.Source.OPERATOR)
        response = self.client.get(reverse("operator:dashboard"))
        self.assertEqual(response.context["load_chart"]["values"], [None] * 23 + [30])
        self.assertEqual([r.spot.parking_id for r in response.context["recent_reports"]], [self.parking.pk])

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

    def test_spot_toggle_without_page_reload(self):
        self.client.force_login(self.operator)
        spot = self.parking.spots.get(number="1")
        response = self.client.post(reverse("parkings:report", args=[spot.pk]), {"status": "occupied"},
                                    HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual((data["state"], data["free"], data["occupied"]), ("occupied", 9, 1))
        spot.refresh_from_db()
        self.assertTrue(spot.is_occupied)
        page = self.client.get(reverse("operator:parking", args=[self.parking.pk]))
        self.assertContains(page, "#spots")  # without JS the page comes back to the grid

    def test_capacity_adds_and_removes_spots(self):
        self.client.force_login(self.operator)
        url = reverse("operator:capacity", args=[self.parking.pk])
        self.client.post(url, {"total": 13, "disabled": 2, "ev": 1})
        types = list(self.parking.spots.values_list("spot_type", flat=True))
        self.assertEqual((len(types), types.count("DISABLED"), types.count("EV")), (13, 2, 1))
        # several spots at once; free spots go first, occupied ones stay
        self.parking.spots.filter(number="1").update(is_occupied=True)
        self.client.post(url, {"total": 5, "disabled": 0, "ev": 0})
        self.assertEqual(self.parking.spots.count(), 5)
        self.assertTrue(self.parking.spots.filter(number="1", is_occupied=True).exists())
        # special spots cannot exceed the total
        self.client.post(url, {"total": 2, "disabled": 3, "ev": 0})
        self.assertEqual(self.parking.spots.count(), 5)

    def test_capacity_keeps_reserved_spots(self):
        from apps.reservations.services import reserve_spot
        self.client.force_login(self.operator)
        url = reverse("operator:capacity", args=[self.parking.pk])
        self.client.post(url, {"total": 1, "disabled": 0, "ev": 0})
        reservation = reserve_spot(User.objects.create_user("drv", password="Local!Test8274"), self.parking)
        self.client.post(url, {"total": 0, "disabled": 0, "ev": 0})
        self.assertTrue(self.parking.spots.filter(pk=reservation.spot_id).exists())
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(url, {"total": 50, "disabled": 0, "ev": 0}).status_code, 403)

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
        self.client.post(reverse("operator:capacity", args=[self.parking.pk]), {"total": 12, "disabled": 0, "ev": 2})
        self.parking.refresh_from_db()
        self.assertEqual(self.parking.price_per_hour, 250)
        self.assertEqual(self.parking.spots.count(), 12)
        self.assertTrue(self.parking.spots.filter(number="12", spot_type="EV").exists())


class SensorModeTests(TestCase):
    def setUp(self):
        district = District.objects.create(name="Almaly")
        self.kbtu = Parking.objects.create(name="KBTU — zone", district=district, address="A", latitude=43.2,
                                           longitude=76.9)
        self.mall = Parking.objects.create(name="Mall", district=district, address="B", latitude=43.2,
                                           longitude=76.9)
        for p in (self.kbtu, self.mall):
            ParkingSpot.objects.bulk_create(ParkingSpot(parking=p, number=str(i)) for i in range(1, 4))

    def test_sensor_parking_shows_spot_plan(self):
        from .services import has_sensors
        self.assertTrue(has_sensors(self.kbtu))
        self.assertFalse(has_sensors(self.mall))
        self.assertContains(self.client.get(self.kbtu.get_absolute_url()), 'id="spots"')
        page = self.client.get(self.mall.get_absolute_url())
        self.assertNotContains(page, 'id="spots"')
        self.assertContains(page, 'id="free-count"')
        self.assertTrue(self.client.get(reverse("api:parking", args=[self.kbtu.pk])).json()["sensors"])

    @override_settings(SENSOR_PARKING_KEYWORDS=["Mall"])
    def test_sensor_list_is_configurable(self):
        self.assertContains(self.client.get(self.mall.get_absolute_url()), 'id="spots"')


class LiveSimulationTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        district = District.objects.create(name="Medeu")
        parking = Parking.objects.create(name="Mall", district=district, address="A", latitude=43.2,
                                         longitude=76.9, parking_type="MALL")
        ParkingSpot.objects.bulk_create(ParkingSpot(parking=parking, number=str(i)) for i in range(1, 41))

    def test_off_by_default(self):
        from .simulation import maybe_simulate
        self.assertFalse(maybe_simulate())

    @override_settings(LIVE_SIMULATION_SECONDS=60)
    def test_steps_during_requests_at_most_once_per_interval(self):
        from apps.analytics.models import OccupancySnapshot
        from .simulation import maybe_simulate
        self.assertTrue(maybe_simulate())
        self.assertFalse(maybe_simulate())  # too early for the next step
        self.assertEqual(OccupancySnapshot.objects.count(), 1)
        self.assertEqual(self.client.get(reverse("api:parkings")).status_code, 200)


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
        reserve_spot(driver, parking)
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
