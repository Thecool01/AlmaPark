from django.core.management.base import BaseCommand
from django.db import transaction
from apps.parkings.models import District, Parking, ParkingSpot

class Command(BaseCommand):
    help = "Create clearly labelled fictional demo parking data (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        for name, district_name, lat, lon, rate in [
            ("Demo Central Parking", "Medeu", "43.250000", "76.950000", 250),
            ("Demo West Parking", "Bostandyk", "43.220000", "76.880000", 150),
            ("Demo North Parking", "Almaly", "43.260000", "76.910000", 200),
        ]:
            district, _ = District.objects.get_or_create(name=district_name)
            parking, _ = Parking.objects.get_or_create(
                name=name, district=district,
                defaults={"address": "Fictional demonstration address", "latitude": lat,
                          "longitude": lon, "hourly_rate": rate, "opening_hours": "08:00–22:00",
                          "is_demo": True},
            )
            for i in range(1, 9):
                ParkingSpot.objects.get_or_create(parking=parking, number=f"A{i:02}", defaults={
                    "occupancy": ParkingSpot.Occupancy.OCCUPIED if i % 3 == 0 else ParkingSpot.Occupancy.FREE,
                })
        self.stdout.write(self.style.SUCCESS("Demo parking data is ready."))
