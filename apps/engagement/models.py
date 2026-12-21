from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _


class Review(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews",
                             verbose_name=_("user"))
    parking = models.ForeignKey("parkings.Parking", on_delete=models.CASCADE, related_name="reviews",
                                verbose_name=_("parking"))
    rating = models.PositiveSmallIntegerField(_("rating"), validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(_("comment"), max_length=1000, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "parking"], name="one_review_per_user_and_parking"),
            models.CheckConstraint(condition=models.Q(rating__gte=1, rating__lte=5), name="rating_1_to_5"),
        ]
        verbose_name = _("review")
        verbose_name_plural = _("reviews")

    def __str__(self):
        return f"{self.parking} - {self.rating}★ ({self.user})"


class Favorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favorites",
                             verbose_name=_("user"))
    parking = models.ForeignKey("parkings.Parking", on_delete=models.CASCADE, related_name="favorited_by",
                                verbose_name=_("parking"))
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "parking"], name="unique_favorite")]
        verbose_name = _("favorite")
        verbose_name_plural = _("favorites")

    def __str__(self):
        return f"{self.user} ♥ {self.parking}"


class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications",
                             verbose_name=_("user"))
    parking = models.ForeignKey("parkings.Parking", on_delete=models.CASCADE, null=True, blank=True,
                                related_name="notifications", verbose_name=_("parking"))
    message = models.CharField(_("message"), max_length=255)
    is_read = models.BooleanField(_("read"), default=False)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("notification")
        verbose_name_plural = _("notifications")

    def __str__(self):
        return self.message
