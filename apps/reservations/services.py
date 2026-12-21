"""Reservation rules. All changes run in a transaction."""
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone, translation
from django.utils.translation import gettext as _

from apps.parkings.models import ParkingSpot
from apps.parkings.services import reserved_spot_ids

from .models import Reservation

MAX_HOURS = 3


class ReservationError(Exception):
    pass


def expire_reservations():
    """Mark ACTIVE reservations whose time is over as COMPLETED. Returns the number updated."""
    return Reservation.objects.filter(status=Reservation.Status.ACTIVE, end_time__lte=timezone.now()) \
        .update(status=Reservation.Status.COMPLETED)


def _notify(user, parking, message):
    from apps.engagement.models import Notification

    Notification.objects.create(user=user, parking=parking, message=message)


def reserve_spot(user, parking, hours, spot_type=""):
    """Book one available spot for 1..3 hours. Only drivers can book, one booking at a time."""
    if not user.is_authenticated or not user.is_driver:
        raise ReservationError(_("Only drivers can reserve spots."))
    if not 1 <= int(hours) <= MAX_HOURS:
        raise ReservationError(_("Choose a duration from 1 to 3 hours."))
    try:
        with transaction.atomic():
            expire_reservations()
            if Reservation.objects.active().filter(user=user).exists():
                raise ReservationError(_("You already have an active reservation."))
            spots = (ParkingSpot.objects.select_for_update()
                     .filter(parking=parking, is_occupied=False)
                     .exclude(id__in=reserved_spot_ids([parking.pk])))
            if spot_type:
                spots = spots.filter(spot_type=spot_type)
            spot = min(spots, key=lambda s: (len(s.number), s.number), default=None)
            if spot is None:
                raise ReservationError(_("Sorry, there are no free spots."))
            now = timezone.now()
            reservation = Reservation.objects.create(
                user=user, spot=spot, start_time=now, end_time=now + timedelta(hours=int(hours)))
    except IntegrityError:
        # Another request booked the same spot at the same moment.
        raise ReservationError(_("This spot was just booked by someone else. Please try again."))
    with translation.override(user.preferred_language):
        _notify(user, parking, _("Spot #%(number)s at %(name)s is reserved for you until %(time)s.") % {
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
