from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from apps.accounts.admin_mixins import AdminRoleModelAdmin

from .models import District, Parking, ParkingSpot, StatusReport
from .services import parking_counts


@admin.register(District)
class DistrictAdmin(AdminRoleModelAdmin):
    list_display = ("name", "parking_count")
    search_fields = ("name",)

    @admin.display(description=_("parkings"))
    def parking_count(self, obj):
        return obj.parkings.count()


class ParkingSpotInline(admin.TabularInline):
    model = ParkingSpot
    extra = 0

    def has_view_permission(self, request, obj=None):
        return getattr(request.user, "role", None) == "ADMIN"

    has_add_permission = has_change_permission = has_delete_permission = has_view_permission


@admin.register(Parking)
class ParkingAdmin(AdminRoleModelAdmin):
    list_display = ("name", "district", "parking_type", "operator", "price_per_hour", "free_total")
    list_filter = ("district", "parking_type")
    search_fields = ("name", "address", "district__name")
    autocomplete_fields = ("district",)
    inlines = [ParkingSpotInline]

    @admin.display(description=_("free / total"))
    def free_total(self, obj):
        counts = parking_counts([obj])[obj.pk]
        return f"{counts['free']} / {counts['total']}"


@admin.register(ParkingSpot)
class ParkingSpotAdmin(AdminRoleModelAdmin):
    list_display = ("__str__", "spot_type", "is_occupied", "updated_at")
    list_filter = ("is_occupied", "spot_type", "parking")
    search_fields = ("parking__name", "number")
    list_editable = ("is_occupied",)


@admin.register(StatusReport)
class StatusReportAdmin(AdminRoleModelAdmin):
    list_display = ("spot", "is_occupied", "source", "user", "created_at")
    list_filter = ("source", "is_occupied", "created_at")
    search_fields = ("spot__parking__name", "user__username")
    date_hierarchy = "created_at"
