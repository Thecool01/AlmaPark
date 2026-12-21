from django import forms
from django.utils.translation import gettext_lazy as _

from .models import District, Parking


class ParkingFilterForm(forms.Form):
    """Search and filters for the parking list. Every field is optional and validated."""

    SORT_CHOICES = [("name", _("Name")), ("free", _("Most free spots")), ("price", _("Cheapest first")),
                    ("rating", _("Best rated"))]

    q = forms.CharField(label=_("Search"), max_length=100, required=False)
    district = forms.ModelChoiceField(label=_("District"), queryset=District.objects.all(), required=False,
                                      empty_label=_("All districts"))
    parking_type = forms.ChoiceField(label=_("Type"), required=False,
                                     choices=[("", _("All types"))] + list(Parking.Type.choices))
    max_price = forms.IntegerField(label=_("Max price, ₸/hour"), min_value=0, max_value=100000, required=False)
    only_free = forms.BooleanField(label=_("Only with free spots"), required=False)
    covered = forms.BooleanField(label=_("Covered parking (underground / multi-storey)"), required=False)
    has_ev = forms.BooleanField(label=_("EV charging"), required=False)
    has_disabled = forms.BooleanField(label=_("Spots for disabled drivers"), required=False)
    sort = forms.ChoiceField(label=_("Sort"), choices=SORT_CHOICES, required=False)


class OperatorParkingForm(forms.ModelForm):
    """What an operator may change about their own parking."""

    class Meta:
        model = Parking
        fields = ("price_per_hour", "opening_hours")


class FreeCountForm(forms.Form):
    free = forms.IntegerField(label=_("Free spots now"), min_value=0, max_value=10000)


class CapacityForm(forms.Form):
    """Number of spots in the parking. The system adds or removes spots to match it."""
    total = forms.IntegerField(label=_("Total spots"), min_value=0, max_value=5000)
    disabled = forms.IntegerField(label=_("Of them for disabled drivers"), min_value=0, max_value=5000, initial=0)
    ev = forms.IntegerField(label=_("Of them with EV charging"), min_value=0, max_value=5000, initial=0)

    def clean(self):
        data = super().clean()
        if all(k in data for k in ("total", "disabled", "ev")) and data["disabled"] + data["ev"] > data["total"]:
            raise forms.ValidationError(_("Special spots cannot be more than the total."))
        return data


class ReportForm(forms.Form):
    status = forms.ChoiceField(choices=[("free", "free"), ("occupied", "occupied")])
