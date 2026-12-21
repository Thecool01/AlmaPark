from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class ReservationQuerySet(models.QuerySet):
    def active(self):
        """Bookings that still block a spot: ACTIVE and not expired."""
        return self.filter(status=Reservation.Status.ACTIVE, end_time__gt=timezone.now())


class Reservation(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", _("Active")
        COMPLETED = "COMPLETED", _("Completed")
        CANCELLED = "CANCELLED", _("Cancelled")

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="reservations", verbose_name=_("user"))
    spot = models.ForeignKey("parkings.ParkingSpot", on_delete=models.CASCADE,
                             related_name="reservations", verbose_name=_("spot"))
    start_time = models.DateTimeField(_("start time"))
    end_time = models.DateTimeField(_("end time"))
    status = models.CharField(_("status"), max_length=10, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    objects = ReservationQuerySet.as_manager()

    class Meta:
        ordering = ["-start_time"]
        constraints = [
            models.CheckConstraint(condition=Q(end_time__gt=F("start_time")), name="reservation_end_after_start"),
            # Database-level guarantee against double booking.
            models.UniqueConstraint(fields=["spot"], condition=Q(status="ACTIVE"),
                                    name="one_active_reservation_per_spot"),
            models.UniqueConstraint(fields=["user"], condition=Q(status="ACTIVE"),
                                    name="one_active_reservation_per_user"),
        ]
        verbose_name = _("reservation")
        verbose_name_plural = _("reservations")

    def __str__(self):
        return f"{self.user} - {self.spot}"

    @property
    def is_current(self):
        return self.status == self.Status.ACTIVE and self.end_time > timezone.now()
