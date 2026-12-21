"""Occupancy simulator used for the demo (see `manage.py simulate`).

Cars arrive or leave so that each parking moves toward its typical occupancy for
the current hour. Spots booked by drivers are never touched. In production this
data would come from drivers, operators, barrier counters or sensors.

On hosting without background processes (PythonAnywhere free), set
ALMAPARK_LIVE_SIMULATION_SECONDS: then `maybe_simulate()` makes one step while the
site is being used, at most once per that many seconds.
"""
import random
import time

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from apps.analytics.occupancy import expected_occupancy

from .models import Parking, ParkingSpot, StatusReport
from .services import notify_favorites, reserved_spot_ids

LAST_STEP_KEY = "almapark:simulation:last-step"
LAST_SNAPSHOT_KEY = "almapark:simulation:last-snapshot"
SNAPSHOT_EVERY_SECONDS = 600


@transaction.atomic  # one commit per step: SQLite on network storage (PythonAnywhere) is slow per commit
def step(rush=False, catch_up=False):
    """Move every parking a little toward its expected occupancy. Returns the number of changes.

    catch_up: also close part of a big gap at once (after the site was idle for hours).
    Changes are written in bulk (a few queries per step instead of several per spot)."""
    now = timezone.localtime()
    reserved = reserved_spot_ids()
    changed_spots, reports, became_free = [], [], []
    for parking in Parking.objects.prefetch_related("spots"):
        spots = [s for s in parking.spots.all() if s.id not in reserved]  # never touch booked spots
        if not spots:
            continue
        free_before = sum(not s.is_occupied for s in spots)
        target = 0.97 if rush else expected_occupancy(parking.parking_type, now.hour + now.minute / 60,
                                                      now.weekday())
        current = 1 - free_before / len(spots)
        moves = random.randint(0, 2)
        if catch_up:
            moves += int(abs(target - current) * len(spots) * 0.3)
        touched = {}
        for _ in range(moves):
            arrive = random.random() < 0.5 + (target - current) * (3 if catch_up else 1)
            candidates = [s for s in spots if s.is_occupied != arrive]
            if not candidates:
                continue
            spot = random.choice(candidates)
            spot.is_occupied = arrive
            touched[spot.id] = spot
            reports.append(StatusReport(spot=spot, is_occupied=arrive, source=StatusReport.Source.SIMULATOR))
            current += (1 if arrive else -1) / len(spots)
        changed_spots.extend(touched.values())
        if free_before == 0 and any(not s.is_occupied for s in spots):
            became_free.append(parking)
    stamp = timezone.now()
    for spot in changed_spots:
        spot.updated_at = stamp
    ParkingSpot.objects.bulk_update(changed_spots, ["is_occupied", "updated_at"], batch_size=500)
    StatusReport.objects.bulk_create(reports, batch_size=500)
    for parking in became_free:
        notify_favorites(parking)
    return len(reports)


@transaction.atomic
def take_snapshots():
    from apps.analytics.services import take_snapshot

    for parking in Parking.objects.all():
        take_snapshot(parking)


def maybe_simulate():
    """One simulator step during a request, if enabled and enough time has passed."""
    interval = settings.LIVE_SIMULATION_SECONDS
    if interval <= 0:
        return False
    now = time.time()
    last = cache.get(LAST_STEP_KEY)
    if last is not None and now - last < interval:
        return False
    cache.set(LAST_STEP_KEY, now, None)
    step(catch_up=last is None or now - last > 10 * interval)
    last_snapshot = cache.get(LAST_SNAPSHOT_KEY)
    if last_snapshot is None or now - last_snapshot >= SNAPSHOT_EVERY_SECONDS:
        cache.set(LAST_SNAPSHOT_KEY, now, None)
        take_snapshots()
    return True
