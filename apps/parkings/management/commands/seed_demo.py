"""Fill the database with real Almaty parking locations, demo users and occupancy history.

Usage:
    python manage.py seed_demo            # idempotent: safe to run again
    python manage.py seed_demo --reset    # delete parkings and their history first

Locations are real Almaty places (coordinates approximate). Spot counts, prices and
occupancy are demo values produced by the simulator, not real-time city data.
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

# name, address, district, lat, lng, type, price per hour (KZT), hours, spots, operator
PARKINGS = [
    ("Dostyk Plaza", "Samal-2, 111", "Medeu", 43.2330, 76.9566, "MALL", 300, "10:00-22:00", 40, "operator"),
    ("Esentai Mall", "Al-Farabi Ave, 77/8", "Bostandyk", 43.2186, 76.9280, "MALL", 400, "10:00-22:00", 40, "operator"),
    ("MEGA Alma-Ata", "Rozybakiev St, 247a", "Bostandyk", 43.2025, 76.8925, "MALL", 200, "10:00-22:00", 48, None),
    ("MEGA Park", "Makatayev St, 127", "Almaly", 43.2645, 76.9295, "MALL", 200, "10:00-22:00", 36, None),
    ("Moskva Metropolitan", "Abay Ave, 109v", "Auezov", 43.2268, 76.8638, "MALL", 150, "10:00-22:00", 30, None),
    ("Asia Park", "Raiymbek Ave, 514a", "Alatau", 43.2408, 76.8645, "MALL", 150, "10:00-22:00", 30, None),
    ("Nurly Tau BC", "Al-Farabi Ave, 17", "Bostandyk", 43.2290, 76.9570, "BUSINESS", 500, "08:00-20:00", 24, None),
    ("Esentai Tower BC", "Al-Farabi Ave, 77/7", "Bostandyk", 43.2179, 76.9268, "BUSINESS", 600, "08:00-20:00", 20, None),
    ("Almaty Towers BC", "Timiryazev St, 15b", "Bostandyk", 43.2275, 76.9118, "BUSINESS", 400, "08:00-20:00", 20, None),
    ("KBTU", "Tole Bi St, 59", "Almaly", 43.2554, 76.9435, "BUSINESS", 0, "08:00-21:00", 16, "operator2"),
    ("Republic Square", "Satpayev St / Zheltoksan St", "Almaly", 43.2385, 76.9455, "STREET", 150, "24/7", 24, None),
    ("Panfilov Park", "Gogol St / Kunaev St", "Medeu", 43.2585, 76.9530, "STREET", 150, "24/7", 20, None),
    ("Arbat (Zhibek Zholy)", "Zhibek Zholy Ave / Furmanov St", "Almaly", 43.2615, 76.9420, "STREET", 200, "24/7", 20, None),
    ("Green Bazaar", "Zhibek Zholy Ave, 53", "Medeu", 43.2638, 76.9530, "STREET", 150, "07:00-19:00", 24, None),
    ("Almaty-2 Railway Station", "Abylai Khan Ave, 1", "Almaly", 43.2715, 76.9395, "STREET", 200, "24/7", 24, None),
    ("Medeu", "Gornaya St, 465", "Medeu", 43.1575, 77.0590, "STREET", 500, "24/7", 30, None),
]

# username, role, first name, language
USERS = [
    ("admin", User.Role.ADMIN, "Admin", "en"),
    ("operator", User.Role.OPERATOR, "Dostyk & Esentai operator", "ru"),
    ("operator2", User.Role.OPERATOR, "KBTU operator", "kk"),
    ("driver", User.Role.DRIVER, "Demo driver", "en"),
    ("aigerim", User.Role.DRIVER, "Aigerim", "kk"),
    ("nurlan", User.Role.DRIVER, "Nurlan", "ru"),
    ("dana", User.Role.DRIVER, "Dana", "ru"),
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
        for parking in Parking.objects.filter(name__in=["Dostyk Plaza", "KBTU", "Esentai Mall"]):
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
