from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.parkings.models import Parking

from .forms import ReservationForm
from .services import ReservationError, cancel_reservation, complete_reservation, expire_reservations, reserve_spot


@login_required
def my_reservations(request):
    if not request.user.is_driver:
        raise PermissionDenied  # reservations are a driver feature
    expire_reservations()
    reservations = request.user.reservations.select_related("spot__parking")[:30]
    return render(request, "reservations/list.html", {"reservations": reservations})


@login_required
@require_POST
def reserve(request, parking_id):
    parking = get_object_or_404(Parking, pk=parking_id)
    form = ReservationForm(request.POST, parking=parking)
    if not form.is_valid():
        messages.error(request, _("Check the reservation form."))
        return redirect(parking)
    try:
        reservation = reserve_spot(request.user, parking, form.cleaned_data["spot_type"],
                                   form.cleaned_data["spot_id"])
    except ReservationError as error:
        messages.error(request, str(error))
        return redirect(parking)
    messages.success(request, _("Spot #%(n)s is reserved for you.") % {"n": reservation.spot.number})
    return redirect("reservations:list")


@login_required
@require_POST
def cancel(request, pk):
    try:
        cancel_reservation(request.user, pk)
        messages.success(request, _("Reservation cancelled."))
    except ReservationError as error:
        messages.error(request, str(error))
    return redirect("reservations:list")


@login_required
@require_POST
def arrive(request, pk):
    try:
        complete_reservation(request.user, pk)
        messages.success(request, _("Welcome! Your reservation is completed."))
    except ReservationError as error:
        messages.error(request, str(error))
    return redirect("reservations:list")
