from django import forms
from django.utils import timezone

from apps.examples.forms import DaisyFormMixin
from apps.money import parse_money
from apps.money.core import MoneyError

from .matching import duplicate_key
from .models import Equipment


class EquipmentForm(DaisyFormMixin, forms.ModelForm):
    loaded_updated_at = forms.CharField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = Equipment
        fields = ["name", "category", "location", "purchase_date", "purchase_price", "status"]
        widgets = {
            "purchase_date": forms.DateInput(
                format="%d/%m/%Y", attrs={"placeholder": "DD/MM/YYYY"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["purchase_date"].input_formats = ["%d/%m/%Y", "%Y-%m-%d"]
        self.fields["location"].required = False
        if self.instance.pk and not self.is_bound:
            self.fields["loaded_updated_at"].initial = self.instance.updated_at.isoformat()

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise forms.ValidationError("Name is required.")
        return name

    def clean_purchase_date(self):
        value = self.cleaned_data["purchase_date"]
        if value > timezone.localdate():
            raise forms.ValidationError("Purchase date cannot be in the future.")
        return value

    def clean_purchase_price(self):
        value = self.cleaned_data["purchase_price"]
        try:
            amount = parse_money(value)
        except MoneyError as exc:
            raise forms.ValidationError("Enter a valid price.") from exc
        if amount <= 0:
            raise forms.ValidationError("Price must be greater than zero.")
        return amount

    def clean(self):
        cleaned = super().clean()
        if self.instance.pk:
            loaded = cleaned.get("loaded_updated_at") or ""
            current = self.instance.updated_at.isoformat()
            if loaded and loaded != current:
                raise forms.ValidationError(
                    "This item was changed by someone else. Reload the page and try again."
                )
        name = cleaned.get("name")
        purchase_date = cleaned.get("purchase_date")
        location = cleaned.get("location") or ""
        if name and purchase_date:
            key = duplicate_key(name, purchase_date, location)
            others = Equipment.objects.for_team(self.instance.team)
            if self.instance.pk:
                others = others.exclude(pk=self.instance.pk)
            for item in others:
                if duplicate_key(item.name, item.purchase_date, item.location) == key:
                    raise forms.ValidationError(
                        "An item with this name, purchase date and location already exists."
                    )
        return cleaned
