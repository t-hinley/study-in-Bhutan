import re

from django import forms
from django.core.exceptions import ValidationError

from .models import Enquiry

NOT_SURE = "Not sure yet"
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
    """The apply form on a program page (and the general enquiry form when no program is chosen)."""

    website = forms.CharField(required=False, label="Leave this empty")  # honeypot: people never see it
    intake = forms.ChoiceField(required=False, label="Which intake?")

    class Meta:
        model = Enquiry
        fields = ["full_name", "email", "phone", "citizenship", "intake", "education", "english", "message"]
        labels = {"full_name": "Full name (as in your passport)", "phone": "Mobile number (with country code)",
                  "education": "Highest qualification (optional)", "english": "English test and score (optional)",
                  "message": "Anything else? (optional)"}
        widgets = {
            "full_name": forms.TextInput(attrs={"autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "phone": forms.TextInput(attrs={"autocomplete": "tel", "inputmode": "tel", "placeholder": "+975 17 123 456"}),
            "citizenship": forms.TextInput(attrs={"autocomplete": "country-name"}),
            "education": forms.TextInput(attrs={"placeholder": "For example Class XII, 2025"}),
            "english": forms.TextInput(attrs={"placeholder": "IELTS 6.5, or taught in English"}),
            "message": forms.Textarea(attrs={"rows": 3, "placeholder": "For example a question about the program"}),
        }

    def __init__(self, *args, program=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.program = program
        intakes = program.intake_list if program else []
        if intakes:
            self.fields["intake"].choices = [("", "Choose an intake")] + [
                (i["label"], i["label"] + (" (applications open)" if i["open"] else "")) for i in intakes
            ] + [(NOT_SURE, NOT_SURE)]
            self.fields["intake"].required = True
            self.fields["intake"].error_messages["required"] = "Choose an intake, or Not sure yet."
        else:
            del self.fields["intake"]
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
        if self.program:
            enquiry.program = self.program
            enquiry.program_name = f"{self.program.name}, {self.program.institution.name}"[:260]
        if commit:
            enquiry.save()
        return enquiry
