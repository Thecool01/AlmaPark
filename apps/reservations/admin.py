from django.contrib import admin

from apps.accounts.admin_mixins import AdminRoleModelAdmin

from .models import Reservation


@admin.register(Reservation)
class ReservationAdmin(AdminRoleModelAdmin):
    list_display = ("user", "spot", "start_time", "end_time", "status")
    list_filter = ("status", "start_time")
    search_fields = ("user__username", "spot__parking__name")
    date_hierarchy = "start_time"
