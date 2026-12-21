from django.http import JsonResponse
from django.shortcuts import render

from apps.parkings.models import District, Parking
from apps.parkings.services import recent_parkings


def home(request):
    """Landing page with the live map."""
    return render(request, "core/home.html", {
        "districts": District.objects.all(),
        "parking_types": Parking.Type.choices,
        "recent": recent_parkings(request),
    })


def health(request):
    return JsonResponse({"status": "ok", "version": "1.0.0"})


def permission_denied(request, exception=None):
    return render(request, "403.html", status=403)


def page_not_found(request, exception=None):
    return render(request, "404.html", status=404)
