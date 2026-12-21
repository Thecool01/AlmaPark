from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.parkings.models import Parking

from .forms import ReviewForm
from .notifications import localized_message
from .services import save_review, toggle_favorite


@login_required
@require_POST
def add_review(request, parking_id):
    parking = get_object_or_404(Parking, pk=parking_id)
    if not request.user.is_driver:
        raise PermissionDenied  # operators must not rate parkings
    form = ReviewForm(request.POST)
    if form.is_valid():
        _review, created = save_review(request.user, parking, form.cleaned_data["rating"],
                                       form.cleaned_data["comment"])
        messages.success(request, _("Thank you for your review!") if created else _("Your review was updated."))
    else:
        messages.error(request, _("Check the review form."))
    return redirect(parking)


@login_required
@require_POST
def favorite(request, parking_id):
    parking = get_object_or_404(Parking, pk=parking_id)
    added = toggle_favorite(request.user, parking)
    if request.headers.get("Accept") == "application/json":
        return JsonResponse({"label": "♥ " + _("In favourites") if added else "♡ " + _("Add to favourites")})
    messages.success(request, _("Added to favourites.") if added else _("Removed from favourites."))
    return redirect(parking)


@login_required
def favorites(request):
    from apps.parkings.services import attach_counts

    parkings = attach_counts(Parking.objects.filter(favorited_by__user=request.user).select_related("district"))
    return render(request, "engagement/favorites.html", {"parkings": parkings})


@login_required
def notifications(request):
    items = list(request.user.notifications.select_related("parking")[:50])
    for item in items:
        item.localized_message = localized_message(item.message)
    return render(request, "engagement/notifications.html", {"items": items})


@login_required
@require_POST
def mark_all_read(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    return redirect("engagement:notifications")
