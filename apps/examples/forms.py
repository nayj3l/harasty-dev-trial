from django import forms

from .models import Supplier


class DaisyFormMixin:
    """Give every widget its DaisyUI 5 class. Candidates may import it from here."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            # Specific widgets first: the multi-choice ones are also Select subclasses.
            if isinstance(widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple)):
                css = "checkbox"
            elif isinstance(widget, forms.RadioSelect):
                css = "radio"
            elif isinstance(widget, forms.FileInput):
                css = "file-input w-full"
            elif isinstance(widget, forms.Select):
                css = "select w-full"
            elif isinstance(widget, forms.Textarea):
                css = "textarea w-full"
            else:
                css = "input w-full"
            widget.attrs["class"] = f"{widget.attrs.get('class', '')} {css}".strip()


class SupplierForm(DaisyFormMixin, forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ["name", "contact_email", "phone", "payment_terms_days", "active"]

    def clean_name(self):
        # Names are unique per team, ignoring case. A form check gives a friendly message.
        name = self.cleaned_data["name"].strip()
        same = Supplier.objects.for_team(self.instance.team).filter(name__iexact=name)
        if self.instance.pk:
            same = same.exclude(pk=self.instance.pk)
        if same.exists():
            raise forms.ValidationError("A supplier with this name already exists.")
        return name
