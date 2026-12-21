"""Occupancy simulator: makes the map 'live' during the demo.

Every few seconds cars arrive or leave so that each parking moves toward its
typical occupancy for the current hour. In production this data would come from
drivers, operators, cameras or sensors (see "Future development").
The logic is in apps/parkings/simulation.py.

Usage: python manage.py simulate --interval 3 [--rush] [--ticks N]
"""
import time

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.parkings.simulation import step, take_snapshots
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
                changes = step(options["rush"])
                self.stdout.write(f"[{timezone.localtime():%H:%M:%S}] {changes} spot changes")
                if tick % options["snapshot_every"] == 0:
                    take_snapshots()
                if not options["ticks"] or tick < options["ticks"]:
                    time.sleep(options["interval"])
        except KeyboardInterrupt:
            self.stdout.write("Simulator stopped.")
