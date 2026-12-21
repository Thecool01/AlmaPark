"""Fill the database with real Almaty parking locations, demo users and occupancy history.

Usage:
    python manage.py seed_demo            # idempotent: safe to run again
    python manage.py seed_demo --reset    # delete parkings and their history first

Locations are real car parks in Almaty taken from OpenStreetMap on 21 Dec 2026
(34 lots around 16 places; the OSM object is noted next to each row). Spot counts (mostly estimated from lot area), prices,
opening hours and occupancy are demo values, not real-time city data. The operator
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
    ("Dostyk Plaza — rooftop/multi-storey car park", "Bekturov St (behind Dostyk Plaza, Zholdasbekov St 111)", "Medeu", 43.232663, 76.956966, "MALL", 300, "10:00-22:00", 300, "operator"),  # way/367827550
    ("Esentai Mall — underground car park", "Al-Farabi Ave 77/8 (Esentai Square)", "Bostandyk", 43.218533, 76.927368, "MALL", 400, "10:00-22:00", 400, "operator"),  # way/1458250238
    ("Esentai Mall — surface lot (Al-Farabi side)", "Al-Farabi Ave, east of Esentai Mall", "Bostandyk", 43.217818, 76.929651, "MALL", 400, "10:00-22:00", 195, "operator"),  # way/383342471
    ("MEGA Alma-Ata — east lot (Rozybakiev St)", "Rozybakiev St 247A", "Bostandyk", 43.201938, 76.893245, "MALL", 200, "10:00-22:00", 180, None),  # way/428911109
    ("MEGA Alma-Ata — south lot (Malakhov St)", "Malakhov St, south of MEGA Alma-Ata", "Bostandyk", 43.200203, 76.893550, "MALL", 200, "10:00-22:00", 270, None),  # way/428620731
    ("MEGA Alma-Ata — underground (entrance Rozybakiev St)", "Rozybakiev St 247A, underground entrance", "Bostandyk", 43.201512, 76.893024, "MALL", 200, "10:00-22:00", 60, None),  # node/4276236482
    ("MEGA Park — main lot", "Makatayev St 127/1", "Almaly", 43.264079, 76.927755, "MALL", 200, "10:00-22:00", 130, None),  # way/1241849791
    ("MEGA Park — west lot", "Makatayev St, west of MEGA Park", "Almaly", 43.264131, 76.926482, "MALL", 200, "10:00-22:00", 200, None),  # way/1252764469
    ("Moskva Metropolitan — lot (Abay/Altynsarin)", "Altynsarin Ave, north of Moskva mall (8th mkr 37/1)", "Auezov", 43.229281, 76.862116, "MALL", 150, "10:00-22:00", 40, None),  # relation/7192800
    ("Asia Park — east lot (Sain St)", "Raiymbek Ave 514A, Sain St side", "Auezov", 43.243643, 76.837299, "MALL", 150, "10:00-22:00", 165, None),  # way/364490948
    ("Asia Park — west lot", "Raiymbek Ave 514A, west side", "Auezov", 43.244167, 76.834040, "MALL", 150, "10:00-22:00", 110, None),  # way/359985103
    ("Nurly Tau — Al-Farabi Ave lot", "Al-Farabi Ave 17 (Nurly Tau)", "Bostandyk", 43.228448, 76.946399, "BUSINESS", 500, "24/7", 200, None),  # way/479090120
    ("Nurly Tau — Panfilov St lot", "Ivan Panfilov St, Nurly Tau complex", "Bostandyk", 43.229744, 76.947131, "BUSINESS", 500, "08:00-20:00", 170, None),  # way/1367933747
    ("Nurly Tau — Pomerantsev St lot", "Pomerantsev St, Nurly Tau complex", "Bostandyk", 43.229702, 76.944910, "BUSINESS", 500, "08:00-20:00", 200, None),  # way/1367933735
    ("Esentai Tower — Al-Farabi lot", "Al-Farabi Ave 77/7", "Bostandyk", 43.218710, 76.930669, "BUSINESS", 600, "08:00-20:00", 30, None),  # way/1378339138
    ("Almaty Towers — south lot (Satpaev/Baizakov)", "Baizakov St 280", "Bostandyk", 43.237476, 76.914461, "BUSINESS", 400, "08:00-20:00", 70, None),  # way/377728034
    ("Almaty Towers — north lot (Baizakov St)", "Baizakov St, north of Almaty Towers", "Bostandyk", 43.238535, 76.913691, "BUSINESS", 400, "08:00-20:00", 205, None),  # way/97519208
    ("KBTU — Kazybek Bi St lot", "Kazybek Bi St (KBTU, Tole Bi 59)", "Almaly", 43.256529, 76.943215, "BUSINESS", 0, "08:00-21:00", 175, "operator2"),  # way/1458055616
    ("KBTU — Abylai Khan Ave lot", "Kazybek Bi St / Abylai Khan Ave corner", "Almaly", 43.255529, 76.942340, "BUSINESS", 0, "08:00-21:00", 95, "operator2"),  # way/1458055628
    ("Republic Square — Satpaev St lot", "Satpaev St, west of Republic Square", "Bostandyk", 43.238447, 76.939971, "STREET", 150, "24/7", 65, None),  # way/238354791
    ("Republic Square — Zheltoksan St south", "Zheltoksan St, south part", "Bostandyk", 43.236132, 76.941111, "STREET", 150, "24/7", 25, None),  # way/1536413802
    ("Republic Square — Zheltoksan St north", "Zheltoksan St, north part", "Bostandyk", 43.239024, 76.942291, "STREET", 150, "24/7", 20, None),  # way/1457790114
    ("Panfilov Park — north (Gogol St)", "Gogol St, north edge of the park", "Medeu", 43.260265, 76.953851, "STREET", 150, "24/7", 15, None),  # way/307457340
    ("Panfilov Park — east (Zenkov St)", "Zenkov St, east edge of the park", "Medeu", 43.257669, 76.956818, "STREET", 150, "24/7", 15, None),  # way/1458041604
    ("Panfilov Park — south (Kazybek Bi St)", "Kazybek Bi St, south-east corner of the park", "Medeu", 43.256698, 76.955859, "STREET", 150, "24/7", 15, None),  # way/1320017098
    ("Panfilov Park — west (Aiteke Bi St)", "Aiteke Bi St, west of the park", "Medeu", 43.258621, 76.948671, "STREET", 150, "24/7", 55, None),  # way/1460207997
    ("Arbat — Zhibek Zholy lot", "Zhibek Zholy Ave at Nazarbayev Ave (Arbat)", "Almaly", 43.261846, 76.946625, "STREET", 200, "24/7", 30, None),  # way/1316841639
    ("Arbat — Alimzhanov St lot", "Alimzhanov St, west end of Arbat", "Almaly", 43.262796, 76.941460, "STREET", 200, "24/7", 25, None),  # way/1250666352
    ("Green Bazaar — multi-storey car park", "Makatayev St 45/1 (Nusupbekov St)", "Medeu", 43.265370, 76.955619, "STREET", 150, "07:00-19:00", 420, None),  # way/1460109518
    ("Green Bazaar — Zenkov St lot", "Zenkov St, south of Green Bazaar", "Medeu", 43.263575, 76.956181, "STREET", 150, "24/7", 150, None),  # way/1463690996
    ("Green Bazaar — Pushkin St paid parking", "Pushkin St, west of Green Bazaar", "Medeu", 43.265339, 76.952355, "STREET", 150, "24/7", 70, None),  # way/1427512048
    ("Almaty-2 — station forecourt", "Abylai Khan Ave 1 (station square)", "Zhetysu", 43.273265, 76.938953, "STREET", 200, "24/7", 15, None),  # way/1248266556
    ("Almaty-2 — multi-storey car park", "Abylai Khan Ave 3A", "Zhetysu", 43.272927, 76.937824, "STREET", 200, "24/7", 220, None),  # way/142742558
    ("Medeu — main lot", "Kerey-Zhanibek Khandar St 465", "Medeu", 43.159036, 77.057580, "STREET", 500, "24/7", 220, None),  # way/171504573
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
        for parking in Parking.objects.filter(name__in=["Dostyk Plaza — rooftop/multi-storey car park",
                                                      "KBTU — Kazybek Bi St lot",
                                                      "Esentai Mall — underground car park"]):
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
