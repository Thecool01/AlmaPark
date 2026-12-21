"""Reservation rules. All changes run in a transaction.

Booking model: a driver books a spot while driving there. The spot is held for
HOLD_MINUTES; if the driver does not arrive, the booking is cancelled automatically
(a no-show). A booking never changes physical occupancy. As soon as the spot becomes
occupied (driver presses "I have arrived", a driver report, the operator or the
simulator), the booking is closed; how long the car stays is then tracked only by
the spot's occupancy.
"""
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone, translation
from django.utils.translation import gettext as _

from apps.parkings.models import ParkingSpot
from apps.parkings.services import reserved_spot_ids

from .models import Reservation

HOLD_MINUTES = 15
MAX_MISSED_PER_DAY = 3  # cancelled bookings and no-shows per driver per day


class ReservationError(Exception):
    pass


def expire_reservations():
    """No-shows: ACTIVE bookings whose 15 minutes are over are cancelled. Returns the number updated."""
    expired = Reservation.objects.filter(status=Reservation.Status.ACTIVE, end_time__lte=timezone.now())
    # Read first: an UPDATE would lock the SQLite database on every map refresh even when nothing expired.
    if not expired.exists():
        return 0
    return expired.update(status=Reservation.Status.CANCELLED)


def missed_today(user):
    """Bookings of this driver cancelled today, by the driver or as a no-show."""
    start_of_day = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    return Reservation.objects.filter(user=user, status=Reservation.Status.CANCELLED,
                                      start_time__gte=start_of_day).count()


def _notify(user, parking, message):
    from apps.engagement.models import Notification

    Notification.objects.create(user=user, parking=parking, message=message)


# When the driver does not pick a spot, regular spots are offered first, so spots
# for disabled drivers and EV chargers stay available for the people who need them.
TYPE_PRIORITY = {ParkingSpot.SpotType.REGULAR: 0, ParkingSpot.SpotType.EV: 1, ParkingSpot.SpotType.DISABLED: 2}


def reserve_spot(user, parking, spot_type="", spot_id=None):
    """Hold a spot for 15 minutes: the spot the driver chose (spot_id), or the best free one.

    Only drivers can book, one booking at a time, at most 3 missed bookings a day."""
    if not user.is_authenticated or not user.is_driver:
        raise ReservationError(_("Only drivers can reserve spots."))
    try:
        with transaction.atomic():
            expire_reservations()
            if Reservation.objects.active().filter(user=user).exists():
                raise ReservationError(_("You already have an active reservation."))
            if missed_today(user) >= MAX_MISSED_PER_DAY:
                raise ReservationError(_("You have cancelled or missed 3 reservations today. "
                                         "You can reserve again tomorrow."))
            spots = (ParkingSpot.objects.select_for_update()
                     .filter(parking=parking, is_occupied=False)
                     .exclude(id__in=reserved_spot_ids([parking.pk])))
            if spot_id:
                spot = spots.filter(pk=spot_id).first()
                if spot is None:
                    raise ReservationError(_("This spot is not free any more. Please choose another one."))
            else:
                if spot_type:
                    spots = spots.filter(spot_type=spot_type)
                spot = min(spots, key=lambda s: (TYPE_PRIORITY.get(s.spot_type, 9), len(s.number), s.number),
                           default=None)
            if spot is None:
                raise ReservationError(_("Sorry, there are no free spots."))
            now = timezone.now()
            reservation = Reservation.objects.create(
                user=user, spot=spot, start_time=now, end_time=now + timedelta(minutes=HOLD_MINUTES))
    except IntegrityError:
        # Another request booked the same spot at the same moment.
        raise ReservationError(_("This spot was just booked by someone else. Please try again."))
    with translation.override(user.preferred_language):
        _notify(user, parking, _("Spot #%(number)s at %(name)s is held for you until %(time)s. "
                             "If you do not arrive by then, the reservation is cancelled automatically.") % {
            "number": spot.number, "name": parking.name,
            "time": timezone.localtime(reservation.end_time).strftime("%H:%M")})
    return reservation


@transaction.atomic
def cancel_reservation(user, reservation_id):
    reservation = (Reservation.objects.select_for_update().select_related("spot__parking")
                   .filter(pk=reservation_id, user=user, status=Reservation.Status.ACTIVE).first())
    if reservation is None:
        raise ReservationError(_("Reservation not found."))
    reservation.status = Reservation.Status.CANCELLED
    reservation.save(update_fields=["status"])
    return reservation


@transaction.atomic
def complete_reservation(user, reservation_id):
    """Driver has arrived: the booking ends and the spot becomes physically occupied."""
    from apps.parkings.models import StatusReport
    from apps.parkings.services import set_spot_status

    reservation = (Reservation.objects.select_for_update().select_related("spot")
                   .filter(pk=reservation_id, user=user, status=Reservation.Status.ACTIVE).first())
    if reservation is None:
        raise ReservationError(_("Reservation not found."))
    reservation.status = Reservation.Status.COMPLETED
    reservation.save(update_fields=["status"])
    set_spot_status(reservation.spot, True, StatusReport.Source.DRIVER, None)
    return reservation


def nearest_free_spot(spot):
    """A free, unbooked spot in the same parking: same type first, then the closest number."""
    candidates = (ParkingSpot.objects.filter(parking_id=spot.parking_id, is_occupied=False)
                  .exclude(pk=spot.pk).exclude(id__in=reserved_spot_ids([spot.parking_id])))

    def distance(s):
        try:
            return abs(int(s.number) - int(spot.number))
        except ValueError:
            return 0
    return min(candidates, key=lambda s: (s.spot_type != spot.spot_type, distance(s)), default=None)


def close_on_occupied(spot, reporter=None):
    """Called when a spot becomes physically occupied: its active booking is closed.

    If the spot was taken by someone other than the booking driver, the driver is
    told and offered the nearest free spot in the same parking."""
    reservation = Reservation.objects.active().select_related("user", "spot__parking").filter(spot=spot).first()
    if reservation is None:
        return None
    reservation.status = Reservation.Status.COMPLETED
    reservation.save(update_fields=["status"])
    if reporter is not None and reporter.pk == reservation.user_id:
        return reservation  # the driver reported their own arrival
    parking = reservation.spot.parking
    other = nearest_free_spot(reservation.spot)
    with translation.override(reservation.user.preferred_language):
        message = _("Spot #%(number)s at %(name)s is now marked as occupied, so your reservation is closed.") % {
            "number": reservation.spot.number, "name": parking.name}
        if other is not None:
            message += " " + _("If it was not you, the nearest free spot is #%(number)s.") % {"number": other.number}
        _notify(reservation.user, parking, message)
    return reservation
