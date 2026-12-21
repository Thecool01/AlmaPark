from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from apps.accounts import views as account_views

urlpatterns = [
    path("", include("apps.core.urls")),
    path("parkings/", include("apps.parkings.urls")),
    path("operator/", include("apps.parkings.urls_operator")),
    path("api/", include("apps.parkings.urls_api")),
    path("reservations/", include("apps.reservations.urls")),
    path("me/", include("apps.engagement.urls")),
    path("analytics/", include("apps.analytics.urls")),
    path("accounts/register/", account_views.register, name="register"),
    path("accounts/login/", auth_views.LoginView.as_view(redirect_authenticated_user=True), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/profile/", account_views.profile, name="profile"),
    path("i18n/", include("django.conf.urls.i18n")),
    path("admin/", admin.site.urls),
]

handler403 = "apps.core.views.permission_denied"
handler404 = "apps.core.views.page_not_found"
