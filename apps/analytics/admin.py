from django.contrib import admin

from apps.accounts.admin_mixins import AdminRoleModelAdmin

from .models import OccupancySnapshot


@admin.register(OccupancySnapshot)
class OccupancySnapshotAdmin(AdminRoleModelAdmin):
    list_display = ("parking", "timestamp", "free_spots", "total_spots")
    list_filter = ("parking",)
    date_hierarchy = "timestamp"
