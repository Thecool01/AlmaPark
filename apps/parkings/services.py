"""One status-update service shared by drivers, operators and the simulator.

Physical occupancy (ParkingSpot.is_occupied) and bookings (Reservation) are
separate: a spot is *available* only when it is physically free and has no
active, unexpired reservation.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, F, Q
from django.utils import timezone, translation
from django.utils.translation import gettext as _

from .models import Parking, ParkingSpot, StatusReport

POINTS_PER_REPORT = 5
REPORT_COOLDOWN = timedelta(minutes=2)
MAX_DRIVER_REPORTS_PER_HOUR = 20


class ReportRejected(Exception):
    """Raised when a driver report is refused (spam protection)."""


def reserved_spot_ids(parking_ids=None):
    from apps.reservations.models import Reservation

    qs = Reservation.objects.active()
    if parking_ids is not None:
        qs = qs.filter(spot__parking_id__in=parking_ids)
    return set(qs.values_list("spot_id", flat=True))


def parking_counts(parkings):
    """Return {parking_id: {"total", "occupied", "reserved", "free"}} for the given parkings."""
    ids = [p.pk for p in parkings]
    rows = (ParkingSpot.objects.filter(parking_id__in=ids).values("parking_id")
            .annotate(total=Count("id"), occupied=Count("id", filter=Q(is_occupied=True))))
    result = {pk: {"total": 0, "occupied": 0, "reserved": 0, "free": 0} for pk in ids}
    for row in rows:
        result[row["parking_id"]].update(total=row["total"], occupied=row["occupied"])
    reserved = reserved_spot_ids(ids)
    free_reserved = (ParkingSpot.objects.filter(id__in=reserved, is_occupied=False)
                     .values("parking_id").annotate(n=Count("id")))
    for row in free_reserved:
        result[row["parking_id"]]["reserved"] = row["n"]
    for counts in result.values():
        counts["free"] = counts["total"] - counts["occupied"] - counts["reserved"]
        counts["percent_busy"] = round(100 * (counts["total"] - counts["free"]) / counts["total"]) \
            if counts["total"] else 0
    return result


def attach_counts(parkings):
    """Set .total/.free/.occupied/.reserved/.percent_busy on each parking and return the list."""
    parkings = list(parkings)
    counts = parking_counts(parkings)
    for parking in parkings:
        for key, value in counts[parking.pk].items():
            setattr(parking, key, value)
    return parkings


def spot_states(parking):
    """List of spots with a computed state: free / occupied / reserved."""
    reserved = reserved_spot_ids([parking.pk])
    states = []
    for spot in parking.sorted_spots:
        if spot.is_occupied:
            state = "occupied"
        elif spot.id in reserved:
            state = "reserved"
        else:
            state = "free"
        states.append({"id": spot.id, "number": spot.number, "type": spot.spot_type, "state": state})
    return states


def notify_favorites(parking):
    """Tell drivers who saved this parking that a spot is free again."""
    from apps.engagement.models import Favorite, Notification

    notifications = []
    for fav in Favorite.objects.filter(parking=parking).select_related("user"):
        with translation.override(fav.user.preferred_language):
            message = _("A spot is free again at %(name)s!") % {"name": parking.name}
        notifications.append(Notification(user=fav.user, parking=parking, message=message))
    Notification.objects.bulk_create(notifications)


def check_driver_can_report(user, spot):
    now = timezone.now()
    if StatusReport.objects.filter(user=user, spot=spot, created_at__gte=now - REPORT_COOLDOWN).exists():
        raise ReportRejected(_("You have already reported this spot. Please wait a couple of minutes."))
    if StatusReport.objects.filter(user=user, source=StatusReport.Source.DRIVER,
                                   created_at__gte=now - timedelta(hours=1)).count() >= MAX_DRIVER_REPORTS_PER_HOUR:
        raise ReportRejected(_("Too many reports in the last hour. Please try again later."))


@transaction.atomic
def set_spot_status(spot, is_occupied, source, user=None):
    """Change a spot's physical status, log it, award points and notify favourites.

    Returns True when the status changed. Driver reports are checked for spam
    first and raise ReportRejected when refused.
    """
    spot = ParkingSpot.objects.select_for_update().select_related("parking").get(pk=spot.pk)
    if source == StatusReport.Source.DRIVER and user is not None:
        check_driver_can_report(user, spot)
    if spot.is_occupied == is_occupied:
        return False
    parking = spot.parking
    free_before = parking_counts([parking])[parking.pk]["free"]
    spot.is_occupied = is_occupied
    spot.save(update_fields=["is_occupied", "updated_at"])
    StatusReport.objects.create(spot=spot, user=user, is_occupied=is_occupied, source=source)

    if is_occupied:
        # A booking ends when its spot becomes occupied (see reservations.services).
        from apps.reservations.services import close_on_occupied

        close_on_occupied(spot, user)

    if user is not None and source == StatusReport.Source.DRIVER:
        get_user_model().objects.filter(pk=user.pk).update(points=F("points") + POINTS_PER_REPORT)

    if free_before == 0 and not is_occupied:
        notify_favorites(parking)
    return True


def can_manage(user, parking):
    """Operators manage only their own parkings; administrators manage all."""
    if not user.is_authenticated:
        return False
    return user.is_admin_role or (user.is_operator and parking.operator_id == user.pk)


def managed_parkings(user):
    if user.is_admin_role:
        return Parking.objects.all()
    if user.is_operator:
        return Parking.objects.filter(operator=user)
    return Parking.objects.none()


@transaction.atomic
def set_free_count(parking, target_free, user):
    """Operator enters the number of free spots from the barrier counter."""
    spots = list(ParkingSpot.objects.select_for_update().filter(parking=parking))
    reserved = reserved_spot_ids([parking.pk])
    physical_free = [s for s in spots if not s.is_occupied]
    busy = [s for s in spots if s.is_occupied]
    target_free = max(0, min(len(spots), target_free))
    diff = target_free - len(physical_free)
    if diff > 0:
        to_change = busy[:diff]
    else:
        # Fill unreserved spots first so bookings stay valid.
        to_change = sorted(physical_free, key=lambda s: s.id in reserved)[:-diff]
    for spot in to_change:
        set_spot_status(spot, diff < 0, StatusReport.Source.OPERATOR, user)
    return target_free


class CapacityError(Exception):
    pass


@transaction.atomic
def set_capacity(parking, total, disabled=0, ev=0):
    """Make the parking have `total` spots, of them `disabled` and `ev` special ones.

    Missing spots are added with the next numbers. Extra spots are removed starting
    with free ones with the highest numbers; spots booked by a driver are never removed.
    Returns (added, removed)."""
    spots = list(ParkingSpot.objects.select_for_update().filter(parking=parking))
    reserved = reserved_spot_ids([parking.pk])
    targets = {ParkingSpot.SpotType.DISABLED: disabled, ParkingSpot.SpotType.EV: ev,
               ParkingSpot.SpotType.REGULAR: total - disabled - ev}

    def number(s):
        return int(s.number) if s.number.isdigit() else 0

    to_delete, to_add = [], []
    for spot_type, target in targets.items():
        current = [s for s in spots if s.spot_type == spot_type]
        if len(current) > target:
            # free first, then occupied; highest numbers first; never reserved
            removable = sorted((s for s in current if s.id not in reserved),
                               key=lambda s: (s.is_occupied, -number(s)))
            need = len(current) - target
            if len(removable) < need:
                raise CapacityError(_("Some spots are reserved by drivers right now. Try again in 15 minutes."))
            to_delete += removable[:need]
        else:
            to_add += [spot_type] * (target - len(current))
    ParkingSpot.objects.filter(pk__in=[s.pk for s in to_delete]).delete()
    next_number = max((number(s) for s in spots), default=0) + 1
    ParkingSpot.objects.bulk_create(ParkingSpot(parking=parking, number=str(next_number + i), spot_type=t)
                                    for i, t in enumerate(to_add))
    return len(to_add), len(to_delete)


def has_sensors(parking):
    """Pilot parkings with a sensor on every spot (settings.SENSOR_PARKING_KEYWORDS)."""
    from django.conf import settings

    name = parking.name.lower()
    return any(word.lower() in name for word in settings.SENSOR_PARKING_KEYWORDS)


# --- Covered parkings -------------------------------------------------------
# The data model has no "covered" attribute (ER unchanged), so covered car parks
# are recognised by the type of facility in their name, as written in the seed data.
COVERED_KEYWORDS = ("underground", "multi-storey", "multi-level", "covered", "подзем", "многоуров", "крыт")


def covered_q():
    from django.db.models import Q

    query = Q()
    for word in COVERED_KEYWORDS:
        query |= Q(name__icontains=word)
    return query


def is_covered(parking):
    name = parking.name.lower()
    return any(word in name for word in COVERED_KEYWORDS)


# --- Recently viewed parkings (stored in the session, no extra table) ------
RECENT_SESSION_KEY = "recent_parkings"
RECENT_LIMIT = 6


def remember_parking(request, parking_id):
    recent = [pk for pk in request.session.get(RECENT_SESSION_KEY, []) if pk != parking_id]
    request.session[RECENT_SESSION_KEY] = ([parking_id] + recent)[:RECENT_LIMIT]


def recent_parkings(request):
    """Recently opened parkings, then parkings from the user's recent reservations."""
    ids = list(request.session.get(RECENT_SESSION_KEY, []))
    user = request.user
    if user.is_authenticated and user.is_driver:
        for pk in user.reservations.values_list("spot__parking_id", flat=True)[:10]:
            if pk not in ids:
                ids.append(pk)
    ids = ids[:RECENT_LIMIT]
    by_id = {p.pk: p for p in Parking.objects.filter(pk__in=ids).select_related("district")}
    return attach_counts([by_id[pk] for pk in ids if pk in by_id])
