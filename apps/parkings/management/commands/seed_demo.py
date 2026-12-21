"""Fill the database with real Almaty parking locations, demo users and occupancy history.

Usage:
    python manage.py seed_demo            # idempotent: safe to run again
    python manage.py seed_demo --reset    # delete parkings and their history first

Locations are real car parks in Almaty taken from 2GIS on 21 Dec 2026 (35 car parks
around 16 places; the 2GIS card id, or OSM object for Esentai Tower, is noted next to each row).
Prices per hour and capacities come from 2GIS where listed; missing ones are demo values.
Covered car parks carry "covered", "underground" or "multi-storey" in their name: the
"Covered" filter relies on it because the data model has no such field. Occupancy is simulated, not real-time city data. The operator
column links parkings to the demo accounts for the operator cabinet, not to real companies.
"""
import random
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.analytics.models import OccupancySnapshot
from apps.analytics.occupancy import expected_occupancy
from apps.engagement.models import Favorite, Notification, Review
from apps.parkings.models import District, Parking, ParkingSpot

DISTRICTS = ["Alatau", "Almaly", "Auezov", "Bostandyk", "Medeu", "Nauryzbay", "Turksib", "Zhetysu"]

# name, address, district, lat, lng, type, demo price per hour (KZT), hours, spots, demo operator login
PARKINGS = [
    ("Dostyk Plaza — underground parking", "Samal-2 microdistrict, 111", "Medeu", 43.232612, 76.956927, "MALL", 500, "24/7", 500, "operator"),  # 2gis 70000001054953214
    ("Dostyk Plaza — outdoor/rooftop parking", "Zholdasbekov St 111", "Medeu", 43.232729, 76.956713, "MALL", 500, "10:00-22:00", 300, "operator"),  # 2gis 70000001054917623
    ("Esentai Mall — covered parking (Esentai complex)", "Al-Farabi Ave 77/8", "Bostandyk", 43.217999, 76.927590, "MALL", 700, "24/7", 710, "operator"),  # 2gis 70000001054952754
    ("MEGA Alma-Ata — east lot", "Rozybakiev St 247A", "Bostandyk", 43.202048, 76.893458, "MALL", 600, "24/7", 105, None),  # 2gis 70000001057445211
    ("MEGA Alma-Ata — south lot", "Rozybakiev St 247A, south side", "Bostandyk", 43.200290, 76.893531, "MALL", 600, "10:00-22:00", 297, None),  # 2gis 70000001057445227
    ("MEGA Alma-Ata — north lot", "Rozybakiev St 247A, north side", "Bostandyk", 43.203365, 76.893662, "MALL", 600, "24/7", 341, None),  # 2gis 70000001054848383
    ("MEGA Alma-Ata — covered parking at Rozybakiev 263", "Rozybakiev St 263", "Bostandyk", 43.201569, 76.892161, "MALL", 200, "10:00-22:00", 542, None),  # 2gis 9430468281761864
    ("MEGA Alma-Ata — parking at Rozybakiev 247a (west)", "Rozybakiev St 247a", "Bostandyk", 43.203207, 76.891661, "MALL", 200, "10:00-22:00", 497, None),  # 2gis 9430468281761801
    ("MEGA Park — covered parking", "Seifullin Ave 483", "Almaly", 43.263989, 76.929636, "MALL", 500, "10:00-22:00", 665, None),  # 2gis 70000001091227001
    ("MEGA Park — north lot", "Makatayev St 127/1, north side", "Almaly", 43.264952, 76.929322, "MALL", 500, "24/7", 91, None),  # 2gis 70000001057444345
    ("MEGA Park — south lot (Makatayev St)", "Makatayev St 127/1, south side", "Almaly", 43.263121, 76.928687, "MALL", 500, "10:00-22:00", 45, None),  # 2gis 70000001057444351
    ("Moskva Metropolitan — covered mall parking", "8th microdistrict 37/1", "Auezov", 43.228414, 76.864907, "MALL", 150, "10:00-22:00", 40, None),  # 2gis 70000001057443666
    ("Asia Park — Parqour parking", "Raiymbek Ave 514A", "Auezov", 43.243867, 76.837324, "MALL", 200, "24/7", 200, None),  # 2gis 70000001093671699
    ("Nurly Tau — business centre parking", "Al-Farabi Ave 17 (Nurly Tau)", "Bostandyk", 43.232423, 76.945307, "BUSINESS", 300, "08:00-20:00", 300, None),  # 2gis 70000001110906180
    ("Nurly Tau — Urban parking (Al-Farabi)", "Al-Farabi Ave, Nurly Tau", "Bostandyk", 43.228790, 76.945299, "BUSINESS", 400, "24/7", 500, None),  # 2gis 70000001116764598
    ("Nurly Tau — Almaty Parking zone 4801", "Al-Farabi Ave, Nurly Tau", "Bostandyk", 43.228500, 76.946131, "BUSINESS", 200, "24/7", 166, None),  # 2gis 70000001097175310
    ("Esentai Tower — Al-Farabi lot", "Al-Farabi Ave 77/7", "Bostandyk", 43.218710, 76.930669, "BUSINESS", 600, "08:00-20:00", 30, None),  # osm way/1378339138
    ("Almaty Towers — business centre parking", "Baizakov St 280", "Bostandyk", 43.237438, 76.914413, "BUSINESS", 200, "24/7", 100, None),  # 2gis 70000001054917371
    ("KBTU — Kazybek Bi St (zone 2006)", "Kazybek Bi St, KBTU", "Almaly", 43.256571, 76.942993, "BUSINESS", 200, "24/7", 50, "operator2"),  # 2gis 70000001110950799
    ("KBTU — Abylai Khan Ave (zone 2006)", "Abylai Khan Ave, KBTU", "Almaly", 43.255548, 76.941307, "BUSINESS", 200, "24/7", 30, "operator2"),  # 2gis 70000001079823235
    ("Republic Square — Satpaev St (zone 4005)", "Satpaev St, south of Republic Square", "Bostandyk", 43.236932, 76.944733, "STREET", 200, "24/7", 40, None),  # 2gis 70000001110950072
    ("Republic Square — Satpaev/Zheltoksan (zone 4005)", "Satpaev St at Zheltoksan St", "Bostandyk", 43.236859, 76.943186, "STREET", 200, "24/7", 15, None),  # 2gis 70000001057445392
    ("Panfilov Park — north (Gogol St)", "Gogol St, north edge of the park", "Medeu", 43.260310, 76.951251, "STREET", 200, "24/7", 28, None),  # 2gis 70000001105077080
    ("Panfilov Park — east (Zenkov St)", "Zenkov St, east edge of the park", "Medeu", 43.257236, 76.956058, "STREET", 200, "24/7", 10, None),  # 2gis 70000001110958627
    ("Panfilov Park — south (Kazybek Bi St)", "Kazybek Bi St, south edge of the park", "Medeu", 43.257176, 76.953360, "STREET", 200, "24/7", 50, None),  # 2gis 70000001092446054
    ("Panfilov Park — west", "West edge of the park", "Medeu", 43.259213, 76.949528, "STREET", 200, "24/7", 15, None),  # 2gis 70000001110950774
    ("Panfilov Park — covered garage (Valikhanov 49)", "Valikhanov St 49", "Medeu", 43.261635, 76.950650, "STREET", 150, "24/7", 200, None),  # 2gis 9429940001288516
    ("Arbat — Zhibek Zholy (zone 2047)", "Zhibek Zholy Ave, Arbat", "Almaly", 43.263249, 76.943805, "STREET", 200, "24/7", 50, None),  # 2gis 70000001057442384
    ("Arbat — east end (zone 6058)", "Arbat, Nazarbayev Ave side", "Almaly", 43.261481, 76.947494, "STREET", 100, "24/7", 40, None),  # 2gis 70000001110949043
    ("Green Bazaar — covered parking", "Makatayev St 45/1", "Medeu", 43.265403, 76.955673, "STREET", 500, "24/7", 60, None),  # 2gis 70000001115664894
    ("Green Bazaar — parking Zhibek Zholy 53", "Zhibek Zholy Ave 53", "Medeu", 43.264421, 76.954757, "STREET", 100, "24/7", 400, None),  # 2gis 70000001057442529
    ("Green Bazaar — zone 6547", "Zenkov St, Green Bazaar", "Medeu", 43.264070, 76.955971, "STREET", 200, "24/7", 30, None),  # 2gis 70000001057443216
    ("Almaty-2 — Altyn-Taraz covered parking", "Abylai Khan Ave 3", "Zhetysu", 43.272874, 76.938395, "STREET", 100, "24/7", 500, None),  # 2gis 70000001057445380
    ("Almaty-2 — station square (zone 5033)", "Abylai Khan Ave, Almaty-2 station", "Zhetysu", 43.273268, 76.937120, "STREET", 200, "24/7", 15, None),  # 2gis 70000001057445547
    ("Medeu — sports complex parking", "Kerey-Zhanibek Khandar St 465", "Medeu", 43.159184, 77.058220, "STREET", 500, "24/7", 185, None),  # 2gis 70000001057443479
]

# username, role, first name, language
USERS = [
    ("admin", User.Role.ADMIN, "Admin", "en"),
    ("operator", User.Role.OPERATOR, "Dostyk & Esentai operator", "en"),
    ("operator2", User.Role.OPERATOR, "KBTU operator", "en"),
    ("driver", User.Role.DRIVER, "Demo driver", "en"),
    ("aigerim", User.Role.DRIVER, "Aigerim", "en"),
    ("nurlan", User.Role.DRIVER, "Nurlan", "en"),
    ("dana", User.Role.DRIVER, "Dana", "en"),
]

REVIEWS = [
    (5, "Always easy to find a spot in the morning."),
    (4, "Good parking, but crowded in the evening."),
    (3, "OK, the entrance is hard to find."),
    (5, "Clean and safe, EV chargers work."),
    (2, "Almost always full after 18:00."),
]


class Command(BaseCommand):
    help = "Create demo data: districts, real Almaty parkings, demo users, reviews and occupancy history."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=14, help="Days of hourly occupancy history")
        parser.add_argument("--reset", action="store_true", help="Delete parkings and history first")
        parser.add_argument("--password", default="", help="Password for new demo accounts")

    def demo_password(self, options):
        password = options["password"] or settings.DEMO_PASSWORD
        if password:
            return password
        if settings.DEBUG:
            return "almapark123"  # local development only
        raise CommandError("Set ALMAPARK_DEMO_PASSWORD or pass --password outside DEBUG mode.")

    @transaction.atomic
    def handle(self, *args, **options):
        rng = random.Random(42)
        password = self.demo_password(options)
        if options["reset"]:
            Parking.objects.all().delete()
            Notification.objects.all().delete()

        users = {}
        for username, role, first_name, language in USERS:
            user = User.objects.filter(username=username).first()
            if user is None:
                user = User(username=username, email=f"{username}@almapark.example", role=role,
                            first_name=first_name, preferred_language=language,
                            is_superuser=role == User.Role.ADMIN)
                user.set_password(password)
                user.save()
            users[username] = user

        districts = {name: District.objects.get_or_create(name=name)[0] for name in DISTRICTS}
        now = timezone.localtime().replace(minute=0, second=0, microsecond=0)
        drivers = [u for u in users.values() if u.role == User.Role.DRIVER]

        for name, address, district, lat, lng, ptype, price, hours, count, operator in PARKINGS:
            parking, _ = Parking.objects.update_or_create(name=name, defaults={
                "address": address, "district": districts[district], "latitude": lat, "longitude": lng,
                "parking_type": ptype, "price_per_hour": price, "opening_hours": hours,
                "operator": users.get(operator)})
            existing = set(parking.spots.values_list("number", flat=True))
            share = expected_occupancy(ptype, now.hour, now.weekday())
            new_spots = []
            for i in range(1, count + 1):
                if str(i) in existing:
                    continue
                spot_type = ParkingSpot.SpotType.REGULAR
                if i <= 2:
                    spot_type = ParkingSpot.SpotType.DISABLED
                elif i <= 4 and ptype != "STREET":
                    spot_type = ParkingSpot.SpotType.EV
                new_spots.append(ParkingSpot(parking=parking, number=str(i), spot_type=spot_type,
                                             is_occupied=rng.random() < share))
            ParkingSpot.objects.bulk_create(new_spots)

            if not parking.snapshots.exists():
                snapshots = []
                for h in range(options["days"] * 24, 0, -1):
                    ts = now - timedelta(hours=h)
                    busy = expected_occupancy(ptype, ts.hour, ts.weekday()) + rng.uniform(-0.08, 0.08)
                    occupied = max(0, min(count, round(count * busy)))
                    snapshots.append(OccupancySnapshot(parking=parking, timestamp=ts,
                                                       free_spots=count - occupied, total_spots=count))
                OccupancySnapshot.objects.bulk_create(snapshots)

            if not parking.reviews.exists():
                for driver in rng.sample(drivers, k=rng.randint(1, 3)):
                    rating, comment = rng.choice(REVIEWS)
                    Review.objects.create(user=driver, parking=parking, rating=rating, comment=comment)

        driver = users["driver"]
        for parking in Parking.objects.filter(name__in=["Dostyk Plaza — underground parking",
                                                      "KBTU — Kazybek Bi St (zone 2006)",
                                                      "Esentai Mall — covered parking (Esentai complex)"]):
            Favorite.objects.get_or_create(user=driver, parking=parking)
        if not driver.notifications.exists():
            Notification.objects.create(user=driver, message="Welcome to AlmaPark! Add parkings to favourites "
                                                             "to be notified when spots become free.")

        self.stdout.write(self.style.SUCCESS(
            f"Demo data ready: {Parking.objects.count()} parkings, {ParkingSpot.objects.count()} spots, "
            f"{OccupancySnapshot.objects.count()} history records."))
        self.stdout.write("Demo accounts: " + ", ".join(u for u, *_ in USERS)
                          + ("" if options["password"] or settings.DEMO_PASSWORD
                             else " (password: almapark123, local only)"))
