import json
from pathlib import Path

from django.conf import settings
from django.templatetags.static import static
from django.http import JsonResponse
from django.shortcuts import render

from apps.parkings.forms import ParkingFilterForm
from apps.parkings.services import recent_parkings


def home(request):
    """Landing page with the live map."""
    folder = Path(settings.BASE_DIR) / "static/images/parkings"
    keys = json.loads((folder / "index.json").read_text(encoding="utf-8"))
    credits = json.loads((folder / "credits.json").read_text(encoding="utf-8"))
    photos = {}
    for name, key in keys.items():
        building = key.rsplit("-", 1)[0]
        image = key if (folder / f"{key}.jpg").is_file() else building
        photos[name] = {
            "key": key,
            "url": static(f"images/parkings/{image}.jpg") if (folder / f"{image}.jpg").is_file() else None,
            "credit": credits.get(image),
        }
    recent = recent_parkings(request)
    return render(request, "core/driver.html", {
        "filters": ParkingFilterForm(initial={"sort": "free"}),
        "photos": photos,
        "recent_ids": [p.pk for p in recent],
        "recent": recent,
    })


def health(request):
    return JsonResponse({"status": "ok", "version": "1.0.0"})


def permission_denied(request, exception=None):
    return render(request, "403.html", status=403)


def page_not_found(request, exception=None):
    return render(request, "404.html", status=404)
