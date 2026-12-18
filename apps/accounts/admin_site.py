from django.contrib.admin import AdminSite
from django.contrib.admin.apps import AdminConfig

class AlmaParkAdminSite(AdminSite):
    site_header = "AlmaPark administration"

    def has_permission(self, request):
        return super().has_permission(request) and request.user.role == "ADMIN"

class AlmaParkAdminConfig(AdminConfig):
    default_site = "apps.accounts.admin_site.AlmaParkAdminSite"
