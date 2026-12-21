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

from .models import Parking, StatusReport
from .services import reserved_spot_ids, set_spot_status

LAST_STEP_KEY = "almapark:simulation:last-step"
LAST_SNAPSHOT_KEY = "almapark:simulation:last-snapshot"
SNAPSHOT_EVERY_SECONDS = 600


@transaction.atomic  # one commit per step: SQLite on network storage (PythonAnywhere) is slow per commit
def step(rush=False, catch_up=False):
    """Move every parking a little toward its expected occupancy. Returns the number of changes.

    catch_up: also close part of a big gap at once (after the site was idle for hours)."""
    now = timezone.localtime()
    changes = 0
    reserved = reserved_spot_ids()
    for parking in Parking.objects.prefetch_related("spots"):
        spots = [s for s in parking.spots.all() if s.id not in reserved]
        if not spots:
            continue
        target = 0.97 if rush else expected_occupancy(parking.parking_type, now.hour + now.minute / 60,
                                                      now.weekday())
        current = sum(s.is_occupied for s in spots) / len(spots)
        moves = random.randint(0, 2)
        if catch_up:
            moves += int(abs(target - current) * len(spots) * 0.3)
        for _ in range(moves):
            arrive = random.random() < 0.5 + (target - current) * (3 if catch_up else 1)
            candidates = [s for s in spots if s.is_occupied != arrive]
            if not candidates:
                continue
            spot = random.choice(candidates)
            if set_spot_status(spot, arrive, StatusReport.Source.SIMULATOR):
                spot.is_occupied = arrive
                changes += 1
                current += (1 if arrive else -1) / len(spots)
    return changes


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
