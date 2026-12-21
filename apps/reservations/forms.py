from django import forms
from django.utils.translation import gettext_lazy as _

from apps.parkings.models import ParkingSpot


class ReservationForm(forms.Form):
    spot_type = forms.ChoiceField(label=_("Spot type"), required=False, choices=[
        ("", _("Any spot"))] + list(ParkingSpot.SpotType.choices))
    # The spot the driver pressed on the plan. Empty = pick the best free spot automatically.
    spot_id = forms.IntegerField(required=False, min_value=1, widget=forms.HiddenInput)

    def __init__(self, *args, parking=None, **kwargs):
        super().__init__(*args, **kwargs)
        if parking is not None:
            available = set(parking.spots.values_list("spot_type", flat=True))
            self.fields["spot_type"].choices = [
                (value, label) for value, label in self.fields["spot_type"].choices if not value or value in available]
