"""Occupancy simulator: makes the map 'live' during the demo.

Every few seconds cars arrive or leave so that each parking moves toward its
typical occupancy for the current hour. In production this data would come from
drivers, operators, cameras or sensors (see "Future development").

Usage: python manage.py simulate --interval 3 [--rush] [--ticks N]
"""
import random
import time

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.analytics.occupancy import expected_occupancy
from apps.analytics.services import take_snapshot
from apps.parkings.models import Parking, StatusReport
from apps.parkings.services import reserved_spot_ids, set_spot_status
from apps.reservations.services import expire_reservations


class Command(BaseCommand):
    help = "Simulate real-time parking occupancy changes"

    def add_arguments(self, parser):
        parser.add_argument("--interval", type=float, default=3.0, help="Seconds between ticks")
        parser.add_argument("--ticks", type=int, default=0, help="Stop after N ticks (0 = run until Ctrl+C)")
        parser.add_argument("--rush", action="store_true", help="Demo mode: push parkings toward full")
        parser.add_argument("--snapshot-every", type=int, default=20, help="Save history every N ticks")

    def handle(self, *args, **options):
        tick = 0
        self.stdout.write(self.style.SUCCESS("Simulator started. Press Ctrl+C to stop."))
        try:
            while not options["ticks"] or tick < options["ticks"]:
                tick += 1
                expire_reservations()
                changes = self.step(options["rush"])
                self.stdout.write(f"[{timezone.localtime():%H:%M:%S}] {changes} spot changes")
                if tick % options["snapshot_every"] == 0:
                    for parking in Parking.objects.all():
                        take_snapshot(parking)
                if not options["ticks"] or tick < options["ticks"]:
                    time.sleep(options["interval"])
        except KeyboardInterrupt:
            self.stdout.write("Simulator stopped.")

    def step(self, rush):
        now = timezone.localtime()
        changes = 0
        reserved = reserved_spot_ids()
        for parking in Parking.objects.prefetch_related("spots"):
            spots = [s for s in parking.spots.all() if s.id not in reserved]  # never touch booked spots
            if not spots:
                continue
            target = 0.97 if rush else expected_occupancy(parking.parking_type, now.hour + now.minute / 60,
                                                          now.weekday())
            current = sum(s.is_occupied for s in spots) / len(spots)
            for _ in range(random.randint(0, 2)):
                arrive = random.random() < 0.5 + (target - current)
                candidates = [s for s in spots if s.is_occupied != arrive]
                if not candidates:
                    continue
                spot = random.choice(candidates)
                if set_spot_status(spot, arrive, StatusReport.Source.SIMULATOR):
                    spot.is_occupied = arrive
                    changes += 1
                    current += (1 if arrive else -1) / len(spots)
        return changes
