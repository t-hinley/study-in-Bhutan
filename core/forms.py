import re

from django import forms
from django.core.exceptions import ValidationError

from .models import Enquiry

PHONE_HELP = "Start with + and your country code, for example +975 17 123 456 or +91 98765 43210."


def clean_phone(value):
    raw = (value or "").strip()
    if not re.fullmatch(r"\+?[\d\s().-]+", raw):
        raise ValidationError("Use numbers only. " + PHONE_HELP)
    digits = re.sub(r"\D", "", raw)
    if raw.startswith("00"):
        digits = digits[2:]
    elif not raw.startswith("+"):
        raise ValidationError(PHONE_HELP)
    if not 8 <= len(digits) <= 15 or len(set(digits)) == 1:
        raise ValidationError("That number doesn't look right. " + PHONE_HELP)
    return "+" + digits


class EnquiryForm(forms.ModelForm):
    """The enquiry form: on a study area page (the area is fixed, the student picks a level) and the general
    "Ask a counsellor" page (area and level both optional). Programs aren't listed on the site (decided)."""

    website = forms.CharField(required=False, label="Leave this empty")  # honeypot: people never see it

    class Meta:
        model = Enquiry
        fields = ["full_name", "email", "phone", "citizenship", "field", "level", "education", "english", "message"]
        labels = {"full_name": "Full name (as in your passport)", "phone": "Mobile number (with country code)",
                  "field": "What would you like to study? (optional)", "level": "Study level (optional)",
                  "education": "Highest qualification (optional)", "english": "English test and score (optional)",
                  "message": "Anything else? (optional)"}
        widgets = {
            "full_name": forms.TextInput(attrs={"autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "phone": forms.TextInput(attrs={"autocomplete": "tel", "inputmode": "tel", "placeholder": "+975 17 123 456"}),
            "citizenship": forms.TextInput(attrs={"autocomplete": "country-name"}),
            "education": forms.TextInput(attrs={"placeholder": "For example Class XII, 2025"}),
            "english": forms.TextInput(attrs={"placeholder": "IELTS 6.5, or taught in English"}),
            "message": forms.Textarea(attrs={"rows": 3, "placeholder": "For example a question about a college or course"}),
        }

    def __init__(self, *args, area=None, area_levels=None, fields=None, levels=None, initial_level="", **kwargs):
        """area: the study area of the page (fixed); area_levels: [(value, label)] offered there.
        fields / levels: the choices on the general form (areas and levels that have programs)."""
        super().__init__(*args, **kwargs)
        self.area = area
        if area:
            del self.fields["field"]
            level_choices = area_levels or []
        else:
            if fields is not None:
                self.fields["field"].choices = [("", "Not sure yet")] + [(f, f) for f in fields]
            else:
                self.fields["field"].choices = [("", "Not sure yet")] + list(self.fields["field"].choices)[1:]
            level_choices = levels if levels is not None else list(self.fields["level"].choices)[1:]
        self.fields["level"].choices = [("", "Not sure yet")] + list(level_choices)
        if initial_level in dict(level_choices):
            self.initial["level"] = initial_level
        for name in ("full_name", "email", "phone", "citizenship"):
            self.fields[name].required = True

    def clean_phone(self):
        return clean_phone(self.cleaned_data.get("phone"))

    def clean_full_name(self):
        name = " ".join(self.cleaned_data["full_name"].split())
        if len(name) < 2 or re.search(r"https?://|www\.", name, re.I):
            raise ValidationError("Enter your full name.")
        return name

    def clean_message(self):
        text = self.cleaned_data.get("message", "")
        if len(re.findall(r"https?://", text)) > 2:
            raise ValidationError("Please remove the links from your message.")
        return text

    def save(self, commit=True):
        enquiry = super().save(commit=False)
        if self.area:
            enquiry.field = self.area
        if commit:
            enquiry.save()
        return enquiry
