from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import translation
from django.utils.translation import gettext as _

from .forms import ProfileForm, RegistrationForm


def _with_language(response, code):
    response.set_cookie(settings.LANGUAGE_COOKIE_NAME, code, samesite="Lax")
    return response


def register(request):
    if request.user.is_authenticated:
        return redirect("profile")
    form = RegistrationForm(request.POST or None, initial={"preferred_language": translation.get_language()})
    if request.method == "POST" and form.is_valid():
        user = form.save(commit=False)
        user.role = user.Role.DRIVER  # never trust a role sent by the browser
        user.save()
        login(request, user)
        translation.activate(user.preferred_language)
        messages.success(request, _("Welcome to AlmaPark!"))
        return _with_language(redirect("profile"), user.preferred_language)
    return render(request, "accounts/register.html", {"form": form})


@login_required
def profile(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        translation.activate(user.preferred_language)
        messages.success(request, _("Profile saved."))
        return _with_language(redirect("profile"), user.preferred_language)
    user = request.user
    return render(request, "accounts/profile.html", {
        "form": form,
        "active_reservation": user.reservations.active().select_related("spot__parking").first(),
        "favorites": user.favorites.select_related("parking")[:10],
        "report_count": user.reports.count(),
        "review_count": user.reviews.count(),
    })
