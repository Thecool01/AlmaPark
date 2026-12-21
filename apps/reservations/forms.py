from django import forms
from django.utils.translation import gettext_lazy as _

from apps.parkings.models import ParkingSpot


class ReservationForm(forms.Form):
    hours = forms.TypedChoiceField(label=_("Duration"), coerce=int,
                                   choices=[(1, _("1 hour")), (2, _("2 hours")), (3, _("3 hours"))])
    spot_type = forms.ChoiceField(label=_("Spot type"), required=False, choices=[
        ("", _("Any spot"))] + list(ParkingSpot.SpotType.choices))

    def __init__(self, *args, parking=None, **kwargs):
        super().__init__(*args, **kwargs)
        if parking is not None:
            available = set(parking.spots.values_list("spot_type", flat=True))
            self.fields["spot_type"].choices = [
                (value, label) for value, label in self.fields["spot_type"].choices if not value or value in available]
