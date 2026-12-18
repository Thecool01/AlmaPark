from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils.translation import gettext_lazy as _

class District(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name

class Parking(models.Model):
    class Kind(models.TextChoices):
        MALL = "MALL", _("Shopping centre")
        BUSINESS = "BUSINESS", _("Business centre")
        STREET = "STREET", _("Street")
        OTHER = "OTHER", _("Other")

    name = models.CharField(max_length=150)
    district = models.ForeignKey(District, on_delete=models.PROTECT, related_name="parkings")
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="managed_parkings")
    address = models.CharField(max_length=250)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, validators=[MinValueValidator(-90), MaxValueValidator(90)])
    longitude = models.DecimalField(max_digits=9, decimal_places=6, validators=[MinValueValidator(-180), MaxValueValidator(180)])
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.OTHER)
    hourly_rate = models.PositiveIntegerField(default=0, help_text="KZT/hour")
    opening_hours = models.CharField(max_length=100, blank=True)
    is_demo = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

class ParkingSpot(models.Model):
    class Occupancy(models.TextChoices):
        FREE = "FREE", _("Free")
        OCCUPIED = "OCCUPIED", _("Occupied")

    parking = models.ForeignKey(Parking, on_delete=models.CASCADE, related_name="spots")
    number = models.CharField(max_length=20)
    occupancy = models.CharField(max_length=10, choices=Occupancy.choices, default=Occupancy.FREE)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["parking", "number"], name="unique_spot_number_per_parking"),
        ]
        ordering = ["parking_id", "number"]

    def __str__(self):
        return f"{self.parking}: {self.number}"
