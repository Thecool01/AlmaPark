from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext as _

from .forms import LoginForm, ProfileForm, RegistrationForm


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


class RoleLoginView(LoginView):
    """After sign-in each role lands on its own start page (unless ?next= is given)."""

    form_class = LoginForm
    redirect_authenticated_user = True

    def get_default_redirect_url(self):
        user = self.request.user
        if user.is_admin_role:
            return reverse("admin:index")
        if user.is_operator:
            return reverse("operator:dashboard")
        return reverse("home")
