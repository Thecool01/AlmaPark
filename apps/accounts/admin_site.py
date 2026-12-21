from django.contrib.admin import AdminSite
from django.contrib.admin.apps import AdminConfig


class AlmaParkAdminSite(AdminSite):
    site_header = "AlmaPark administration"
    site_title = "AlmaPark admin"

    def has_permission(self, request):
        # Only active users with the ADMIN role may open the admin panel.
        user = request.user
        return user.is_active and user.is_authenticated and getattr(user, "role", None) == "ADMIN"


class AlmaParkAdminConfig(AdminConfig):
    default_site = "apps.accounts.admin_site.AlmaParkAdminSite"
