from django.contrib.admin import AdminSite
from django.contrib.admin.apps import AdminConfig
from django.utils.translation import gettext as _


class AlmaParkAdminSite(AdminSite):
    site_header = "AlmaPark administration"
    site_title = "AlmaPark admin"

    def index(self, request, extra_context=None):
        # The admin_view wrapper checks the role before this view runs.
        highlights = {
            "User": ("users", _("Users")),
            "Parking": ("parking", _("Parkings")),
            "Reservation": ("calendar", _("Reservations")),
            "Review": ("reviews", _("Reviews")),
        }
        metrics = {}
        for model, model_admin in self._registry.items():
            if model.__name__ in highlights and model_admin.has_view_permission(request):
                icon, label = highlights[model.__name__]
                metrics[icon] = {
                    "label": label, "count": model_admin.get_queryset(request).count(),
                    "url": f"admin:{model._meta.app_label}_{model._meta.model_name}_changelist",
                }
        return super().index(request, {
            "title": _("Administrator dashboard"),
            "metrics": metrics, **(extra_context or {}),
        })

    def has_permission(self, request):
        # Only active users with the ADMIN role may open the admin panel.
        user = request.user
        return user.is_active and user.is_authenticated and getattr(user, "role", None) == "ADMIN"


class AlmaParkAdminConfig(AdminConfig):
    default_site = "apps.accounts.admin_site.AlmaParkAdminSite"
