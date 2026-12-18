from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from apps.accounts import views as account_views

urlpatterns = [
    path("", include("apps.core.urls")),
    path("parkings/", include("apps.parkings.urls")),
    path("accounts/register/", account_views.register, name="register"),
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/profile/", account_views.profile, name="profile"),
    path("i18n/", include("django.conf.urls.i18n")),
    path("admin/", admin.site.urls),
]
