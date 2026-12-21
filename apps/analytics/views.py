from collections import defaultdict

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Avg, Count
from django.shortcuts import render
from django.utils import timezone

from apps.parkings.models import Parking, StatusReport
from apps.parkings.services import attach_counts
from apps.reservations.models import Reservation

from .services import forecast


@login_required
def dashboard(request):
    """City-wide occupancy analytics for parking operators and admins (not for drivers):
    current load, history by hour, forecast and data sources."""
    if not (request.user.is_operator or request.user.is_admin_role):
        raise PermissionDenied
    parkings = attach_counts(Parking.objects.select_related("district").annotate(rating=Avg("reviews__rating")))
    selected = None
    try:
        selected_id = int(request.GET.get("parking", ""))
    except ValueError:
        selected_id = None
    selected = next((p for p in parkings if p.pk == selected_id), parkings[0] if parkings else None)

    by_type, by_district = defaultdict(list), defaultdict(list)
    for p in parkings:
        by_type[str(p.get_parking_type_display())].append(p.percent_busy)
        by_district[p.district.name].append(p.percent_busy)
    avg = lambda values: round(sum(values) / len(values)) if values else 0  # noqa: E731

    today = timezone.localdate()
    sources = dict(StatusReport.objects.filter(created_at__date=today).values_list("source")
                   .annotate(n=Count("id")).values_list("source", "n"))
    total_spots = sum(p.total for p in parkings)
    free_spots = sum(p.free for p in parkings)
    return render(request, "analytics/dashboard.html", {
        "parkings": parkings,
        "selected": selected,
        "forecast": forecast(selected) if selected else None,
        "type_labels": list(by_type), "type_values": [avg(v) for v in by_type.values()],
        "district_labels": list(by_district), "district_values": [avg(v) for v in by_district.values()],
        "source_labels": [str(label) for value, label in StatusReport.Source.choices],
        "source_values": [sources.get(value, 0) for value, label in StatusReport.Source.choices],
        "reports_today": sum(sources.values()),
        "active_reservations": Reservation.objects.active().count(),
        "total_spots": total_spots, "free_spots": free_spots,
        "city_busy": round(100 * (total_spots - free_spots) / total_spots) if total_spots else 0,
        "busiest": sorted(parkings, key=lambda p: -p.percent_busy)[:5],
        "top_rated": sorted([p for p in parkings if p.rating], key=lambda p: -p.rating)[:5],
    })
