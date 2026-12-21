from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Avg, Exists, OuterRef, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.analytics.services import forecast, recent_load
from apps.engagement.forms import ReviewForm
from apps.engagement.models import Favorite
from apps.reservations.forms import ReservationForm

from .forms import CapacityForm, FreeCountForm, OperatorParkingForm, ParkingFilterForm, ReportForm
from .models import District, Parking, ParkingSpot, StatusReport
from .services import (CapacityError, ReportRejected, attach_counts, can_manage, covered_q, has_sensors,
                       remember_parking, set_capacity, set_free_count, set_spot_status,
                       spot_states)


def filter_parkings(params):
    """Apply search + filters. Shared by the list page and the JSON API."""
    form = ParkingFilterForm(params or None)
    parkings = Parking.objects.select_related("district").annotate(rating=Avg("reviews__rating"))
    form.is_valid()  # invalid fields are dropped; valid ones are still applied
    data = getattr(form, "cleaned_data", {})
    q = data.get("q", "").strip()
    if q:
        parkings = parkings.filter(Q(name__icontains=q) | Q(address__icontains=q) | Q(district__name__icontains=q))
    if data.get("district"):
        parkings = parkings.filter(district=data["district"])
    if data.get("covered"):
        parkings = parkings.filter(covered_q())
    if data.get("parking_type"):
        parkings = parkings.filter(parking_type=data["parking_type"])
    if data.get("max_price") is not None:
        parkings = parkings.filter(price_per_hour__lte=data["max_price"])
    for flag, spot_type in (("has_ev", "EV"), ("has_disabled", "DISABLED")):
        if data.get(flag):
            parkings = parkings.filter(Exists(ParkingSpot.objects.filter(parking=OuterRef("pk"), spot_type=spot_type)))
    parkings = attach_counts(parkings)
    if data.get("only_free"):
        parkings = [p for p in parkings if p.free > 0]
    sort = data.get("sort") or "name"
    keys = {
        "name": lambda p: p.name.lower(),
        "free": lambda p: -p.free,
        "price": lambda p: p.price_per_hour,
        "rating": lambda p: -(p.rating or 0),
    }
    parkings.sort(key=keys[sort])
    return form, parkings, q


def parking_list(request):
    """Search page. Drivers see results only after a search; operators/admins see the full list."""
    form, parkings, query = filter_parkings(request.GET)
    show_all = request.user.is_authenticated and (request.user.is_operator or request.user.is_admin_role)
    searched = any(value.strip() for value in request.GET.values())
    if not (searched or show_all):
        parkings = []
    districts = District.objects.filter(name__icontains=query) if query else District.objects.none()
    return render(request, "parkings/list.html", {
        "form": form, "parkings": parkings, "districts": districts, "query": query,
        "searched": searched or show_all})


def parking_detail(request, pk):
    parking = get_object_or_404(Parking.objects.select_related("district", "operator"), pk=pk)
    attach_counts([parking])
    remember_parking(request, parking.pk)
    user = request.user
    own_review = parking.reviews.filter(user=user).first() if user.is_authenticated and user.is_driver else None
    panel = request.GET.get("panel") == "1"
    return render(request, "parkings/content.html" if panel else "parkings/detail.html", {
        "panel": panel,
        "parking": parking,
        "spots": spot_states(parking),
        "reviews": parking.reviews.select_related("user")[:20],
        "review_form": ReviewForm(instance=own_review),
        "reservation_form": ReservationForm(parking=parking),
        "is_favorite": user.is_authenticated and Favorite.objects.filter(user=user, parking=parking).exists(),
        "can_manage": can_manage(user, parking),
        "forecast": forecast(parking),
        "has_sensors": has_sensors(parking),
    })


@login_required
@require_POST
def report_spot(request, spot_id):
    """A driver (or the parking's operator) reports that a spot is free or occupied."""
    spot = get_object_or_404(ParkingSpot.objects.select_related("parking"), pk=spot_id)
    form = ReportForm(request.POST)
    if not form.is_valid():
        messages.error(request, _("Invalid report."))
        return redirect("parkings:detail", spot.parking_id)
    occupied = form.cleaned_data["status"] == "occupied"
    if can_manage(request.user, spot.parking):
        source = StatusReport.Source.OPERATOR
    elif request.user.is_driver:
        source = StatusReport.Source.DRIVER
    else:
        raise PermissionDenied
    wants_json = request.headers.get("Accept", "").startswith("application/json")
    try:
        changed = set_spot_status(spot, occupied, source, request.user)
    except ReportRejected as error:
        if wants_json:
            return JsonResponse({"ok": False, "message": str(error)}, status=400)
        messages.error(request, str(error))
    else:
        if wants_json:
            # Used by the operator's spot grid: update one cell without reloading the page.
            attach_counts([spot.parking])
            state = next(s["state"] for s in spot_states(spot.parking) if s["id"] == spot.id)
            p = spot.parking
            return JsonResponse({"ok": True, "state": state, "free": p.free, "occupied": p.occupied,
                                 "reserved": p.reserved, "total": p.total})
        if not changed:
            messages.info(request, _("Thanks, the status was already up to date."))
        elif source == StatusReport.Source.DRIVER:
            messages.success(request, _("Thank you! You earned 5 points."))
        else:
            messages.success(request, _("Status updated."))
    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()}, request.is_secure()):
        return redirect(next_url)
    return redirect("parkings:detail", spot.parking_id)


# ---------- Parking operator cabinet ----------

def _operator_required(request):
    if not request.user.is_authenticated:
        return False
    if not (request.user.is_operator or request.user.is_admin_role):
        raise PermissionDenied
    return True


@login_required
def operator_dashboard(request):
    _operator_required(request)
    all_parkings = attach_counts(Parking.objects.select_related("district", "operator"))
    for parking in all_parkings:
        parking.is_mine = can_manage(request.user, parking)
    parkings = [parking for parking in all_parkings if parking.is_mine]
    totals = {key: sum(getattr(p, key) for p in parkings) for key in ("total", "free", "occupied", "reserved")}
    recent = (StatusReport.objects.filter(spot__parking__in=[p.pk for p in parkings])
              .select_related("spot__parking", "user")[:15])
    return render(request, "operator/dashboard.html", {
        "counts": totals, "load_chart": recent_load(parkings),
        "parkings": parkings, "recent_reports": recent, "all_parkings": all_parkings})


def _managed_parking(request, pk):
    _operator_required(request)
    parking = get_object_or_404(Parking, pk=pk)
    if not can_manage(request.user, parking):
        raise PermissionDenied
    return parking


@login_required
def operator_parking(request, pk):
    """Edit price and hours, set the free count, add spots, toggle single spots."""
    parking = _managed_parking(request, pk)
    form = OperatorParkingForm(request.POST or None, instance=parking)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Parking details saved."))
        return redirect("operator:parking", pk)
    attach_counts([parking])
    return render(request, "operator/parking.html", {
        "parking": parking, "counts": parking, "form": form, "spots": spot_states(parking),
        "free_form": FreeCountForm(initial={"free": parking.free}),
        "capacity_form": CapacityForm(initial=_capacity_initial(parking)),
        "has_sensors": has_sensors(parking),
    })


def _capacity_initial(parking):
    counts = {t: 0 for t in ParkingSpot.SpotType.values}
    for spot_type in parking.spots.values_list("spot_type", flat=True):
        counts[spot_type] += 1
    return {"total": sum(counts.values()), "disabled": counts["DISABLED"], "ev": counts["EV"]}


@login_required
@require_POST
def operator_set_free(request, pk):
    parking = _managed_parking(request, pk)
    form = FreeCountForm(request.POST)
    if form.is_valid():
        free = set_free_count(parking, form.cleaned_data["free"], request.user)
        messages.success(request, _("%(name)s: %(n)s physically free spots.") % {"name": parking.name, "n": free})
    else:
        messages.error(request, _("Enter a valid number."))
    return redirect("operator:parking", pk)


@login_required
@require_POST
def operator_capacity(request, pk):
    """Operator enters how many spots the parking has; spots are added or removed to match."""
    parking = _managed_parking(request, pk)
    form = CapacityForm(request.POST)
    if not form.is_valid():
        for error in form.non_field_errors() or [_("Enter a valid number.")]:
            messages.error(request, error)
        return redirect("operator:parking", pk)
    data = form.cleaned_data
    try:
        added, removed = set_capacity(parking, data["total"], data["disabled"], data["ev"])
    except CapacityError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("Now %(total)s spots: %(added)s added, %(removed)s removed.") % {
            "total": data["total"], "added": added, "removed": removed})
    return redirect("operator:parking", pk)
