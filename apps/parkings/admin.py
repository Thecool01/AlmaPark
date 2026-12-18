from django.contrib import admin
from .models import District, Parking, ParkingSpot

@admin.register(District)
class DistrictAdmin(admin.ModelAdmin):
    search_fields = ("name",)

@admin.register(Parking)
class ParkingAdmin(admin.ModelAdmin):
    list_display = ("name", "district", "kind", "hourly_rate", "is_demo")
    list_filter = ("district", "kind", "is_demo")
    search_fields = ("name", "address", "district__name")

@admin.register(ParkingSpot)
class ParkingSpotAdmin(admin.ModelAdmin):
    list_display = ("parking", "number", "occupancy", "updated_at")
    list_filter = ("parking", "occupancy")
    search_fields = ("number", "parking__name")
