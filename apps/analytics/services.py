"""Occupancy analytics and a simple forecast based on historical averages."""
from collections import defaultdict
from datetime import timedelta

from django.utils import timezone

from apps.parkings.services import parking_counts

from .models import OccupancySnapshot


def take_snapshot(parking):
    counts = parking_counts([parking])[parking.pk]
    return OccupancySnapshot.objects.create(
        parking=parking, timestamp=timezone.now(), free_spots=counts["free"], total_spots=counts["total"]
    )


def hourly_profile(parking, days=14):
    """Average occupancy (%) for each hour 0..23 over the last `days` days."""
    since = timezone.now() - timedelta(days=days)
    sums, counts = defaultdict(float), defaultdict(int)
    # Plain tuples in one query (model instances here caused one extra query per row).
    rows = parking.snapshots.filter(timestamp__gte=since).values_list("timestamp", "free_spots", "total_spots")
    for timestamp, free_spots, total_spots in rows:
        if total_spots:
            hour = timezone.localtime(timestamp).hour
            sums[hour] += 100 * (total_spots - free_spots) / total_spots
            counts[hour] += 1
    return [round(sums[h] / counts[h]) if counts[h] else 0 for h in range(24)]


def forecast(parking):
    """Forecast for the next 3 hours plus the best and busiest hour, from the hourly profile."""
    profile = hourly_profile(parking)
    now = timezone.localtime()
    upcoming = [((now.hour + i) % 24, profile[(now.hour + i) % 24]) for i in range(1, 4)]
    best_hour = min(range(8, 22), key=lambda h: profile[h])
    busiest_hour = max(range(24), key=lambda h: profile[h])
    return {
        "has_data": any(profile),
        "profile": profile,
        "upcoming": upcoming,
        "best_hour": best_hour,
        "best_value": profile[best_hour],
        "busiest_hour": busiest_hour,
        "busiest_value": profile[busiest_hour],
    }


def recent_load(parkings):
    """Capacity-weighted unavailable share for the last 24 complete local hours."""
    end = timezone.localtime().replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(hours=24)
    rows = OccupancySnapshot.objects.filter(
        parking_id__in=[p.pk for p in parkings], timestamp__gte=start, timestamp__lt=end,
        total_spots__gt=0,
    ).values_list("timestamp", "free_spots", "total_spots")
    available, capacity = [0] * 24, [0] * 24
    for timestamp, free, total in rows:
        hour = (timestamp - start) // timedelta(hours=1)
        available[hour] += free
        capacity[hour] += total
    return {
        "labels": [(start + timedelta(hours=i)).strftime("%H:%M") for i in range(24)],
        "values": [round(100 * (n - free) / n) if n else None for free, n in zip(available, capacity)],
        "has_data": any(capacity),
    }
