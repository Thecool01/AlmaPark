from django.db import models
from django.utils.translation import gettext_lazy as _


class OccupancySnapshot(models.Model):
    """Periodic record of free spots. Used for charts and the forecast."""

    parking = models.ForeignKey("parkings.Parking", on_delete=models.CASCADE, related_name="snapshots",
                                verbose_name=_("parking"))
    timestamp = models.DateTimeField(_("timestamp"))
    free_spots = models.PositiveIntegerField(_("free spots"))
    total_spots = models.PositiveIntegerField(_("total spots"))

    class Meta:
        ordering = ["-timestamp"]
        indexes = [models.Index(fields=["parking", "timestamp"])]
        verbose_name = _("occupancy snapshot")
        verbose_name_plural = _("occupancy snapshots")

    def __str__(self):
        return f"{self.parking} {self.timestamp:%Y-%m-%d %H:%M}: {self.free_spots}/{self.total_spots}"
