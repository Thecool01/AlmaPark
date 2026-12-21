"""Read-only JSON API used by the map and the live spot grid."""
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from apps.reservations.services import expire_reservations

from .models import Parking
from .services import attach_counts, has_sensors, is_covered, spot_states
from .simulation import maybe_simulate
from .views import filter_parkings


def _parking_json(p):
    return {
        "id": p.id, "name": p.name, "address": p.address, "district": p.district.name,
        "lat": float(p.latitude), "lng": float(p.longitude),
        "type": p.parking_type, "type_label": str(p.get_parking_type_display()),
        "price": float(p.price_per_hour), "opening_hours": p.opening_hours,
        "total": p.total, "free": p.free, "occupied": p.occupied, "reserved": p.reserved,
        "rating": round(p.rating, 1) if getattr(p, "rating", None) else None,
        "url": p.get_absolute_url(),
        "covered": is_covered(p),
        "sensors": has_sensors(p),
    }


@require_GET
@never_cache
def parkings(request):
    """GET /api/parkings/?q=&district=&parking_type=&max_price=&only_free=on&sort="""
    expire_reservations()
    maybe_simulate()
    _, items, _ = filter_parkings(request.GET)
    return JsonResponse({"count": len(items), "parkings": [_parking_json(p) for p in items]})


@require_GET
@never_cache
def parking_detail(request, pk):
    """GET /api/parkings/<id>/ — counts and the state of every spot."""
    expire_reservations()
    maybe_simulate()
    parking = get_object_or_404(Parking.objects.select_related("district"), pk=pk)
    attach_counts([parking])
    data = _parking_json(parking)
    data["spots"] = spot_states(parking)
    return JsonResponse(data)
