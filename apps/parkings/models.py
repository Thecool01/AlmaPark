from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg
from django.urls import reverse
from django.utils.translation import gettext, gettext_lazy as _, gettext_noop


DISTRICT_NAMES = (
    gettext_noop("Alatau"),
    gettext_noop("Almaly"),
    gettext_noop("Auezov"),
    gettext_noop("Bostandyk"),
    gettext_noop("Medeu"),
    gettext_noop("Nauryzbay"),
    gettext_noop("Turksib"),
    gettext_noop("Zhetysu"),
)


class District(models.Model):
    name = models.CharField(_("name"), max_length=100, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("district")
        verbose_name_plural = _("districts")

    @classmethod
    def matching(cls, query):
        term = query.casefold()
        names = [name for name in DISTRICT_NAMES if term in gettext(name).casefold()]
        return cls.objects.filter(models.Q(name__icontains=query) | models.Q(name__in=names))

    def __str__(self):
        return gettext(self.name) if self.name in DISTRICT_NAMES else self.name


class Parking(models.Model):
    class Type(models.TextChoices):
        MALL = "MALL", _("Shopping mall")
        BUSINESS = "BUSINESS", _("Business centre")
        STREET = "STREET", _("Street parking")

    district = models.ForeignKey(District, on_delete=models.PROTECT, related_name="parkings",
                                 verbose_name=_("district"))
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="managed_parkings", verbose_name=_("operator"),
        limit_choices_to={"role": "OPERATOR"},
    )
    name = models.CharField(_("name"), max_length=200)
    address = models.CharField(_("address"), max_length=255)
    latitude = models.DecimalField(_("latitude"), max_digits=9, decimal_places=6,
                                   validators=[MinValueValidator(-90), MaxValueValidator(90)])
    longitude = models.DecimalField(_("longitude"), max_digits=9, decimal_places=6,
                                    validators=[MinValueValidator(-180), MaxValueValidator(180)])
    parking_type = models.CharField(_("type"), max_length=10, choices=Type.choices, default=Type.MALL)
    price_per_hour = models.DecimalField(_("price per hour (KZT)"), max_digits=8, decimal_places=2,
                                         default=0, validators=[MinValueValidator(0)])
    opening_hours = models.CharField(_("opening hours"), max_length=50, default="24/7")

    class Meta:
        ordering = ["name"]
        verbose_name = _("parking")
        verbose_name_plural = _("parkings")

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("parkings:detail", args=[self.pk])

    @property
    def sorted_spots(self):
        """Spots in natural order: 1, 2, ..., 10 (not 1, 10, 2)."""
        return sorted(self.spots.all(), key=lambda s: (len(s.number), s.number))

    @property
    def average_rating(self):
        value = self.reviews.aggregate(avg=Avg("rating"))["avg"]
        return round(value, 1) if value else None


class ParkingSpot(models.Model):
    class SpotType(models.TextChoices):
        REGULAR = "REGULAR", _("Regular")
        DISABLED = "DISABLED", _("For disabled drivers")
        EV = "EV", _("EV charging")

    parking = models.ForeignKey(Parking, on_delete=models.CASCADE, related_name="spots",
                                verbose_name=_("parking"))
    number = models.CharField(_("number"), max_length=10)
    spot_type = models.CharField(_("spot type"), max_length=10, choices=SpotType.choices,
                                 default=SpotType.REGULAR)
    # Physical occupancy only. Bookings are stored in Reservation and checked separately.
    is_occupied = models.BooleanField(_("occupied"), default=False)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["parking_id", "number"]
        constraints = [
            models.UniqueConstraint(fields=["parking", "number"], name="unique_spot_number_per_parking"),
        ]
        verbose_name = _("parking spot")
        verbose_name_plural = _("parking spots")

    def __str__(self):
        return f"{self.parking.name} #{self.number}"


class StatusReport(models.Model):
    """Every change of a spot status: who reported it and from which source."""

    class Source(models.TextChoices):
        DRIVER = "DRIVER", _("Driver")
        OPERATOR = "OPERATOR", _("Operator")
        SIMULATOR = "SIMULATOR", _("Simulator")

    spot = models.ForeignKey(ParkingSpot, on_delete=models.CASCADE, related_name="reports",
                             verbose_name=_("spot"))
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="reports", verbose_name=_("user"))
    is_occupied = models.BooleanField(_("occupied"))
    source = models.CharField(_("source"), max_length=10, choices=Source.choices)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "spot", "created_at"])]
        verbose_name = _("status report")
        verbose_name_plural = _("status reports")

    def __str__(self):
        return f"{self.spot} → {'occupied' if self.is_occupied else 'free'} ({self.source})"
