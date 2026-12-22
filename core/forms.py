import re

from django import forms
from django.core.exceptions import ValidationError

from . import phones
from .models import Enquiry



# Practical email check, the same as SD Education's (core/validators.py): a normal local part, a domain with at least
# one dot, a letters-only ending. The browser runs the same pattern (data-email on the box, site.js).
EMAIL_RE = re.compile(
    r"^(?!.*\.\.)[A-Za-z0-9](?:[A-Za-z0-9._%+-]{0,62}[A-Za-z0-9])?"
    r"@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}$"
)
EMAIL_ERROR = "Enter a valid email address, for example name@gmail.com."


# Full name: letters (any language, accents and Dzongkha/Indic vowel signs too), words joined by a space, hyphen,
# apostrophe or full stop (Mary-Jane, O'Brien, Karma D. Wangmo); no digits or symbols. The browser runs the same rule
# (data-name on the box, site.js, with \p{L}\p{M}).
_LETTER = r"(?:(?![\d_])[\w\u0300-\u036f\u0900-\u0dff\u0f0b\u0f0c\u0f71-\u0fbc])"  # not digits; tsheg ་ is a letter here
NAME_RE = re.compile(rf"^{_LETTER}+(?:(?:[ '\u2019-]|\. ?){_LETTER}+)*\.?$")
NAME_BROWSER_RE = r"^[\p{L}\p{M}\u0f0b\u0f0c]+(?:(?:[ '\u2019-]|\. ?)[\p{L}\p{M}\u0f0b\u0f0c]+)*\.?$"
NAME_ERROR = "Use letters only, as in your passport, for example Karma Dorji Wangmo."


def tidy_name(name):
    """Make capitals uniform: a word typed all in small letters (or all in capitals) gets a capital first letter,
    also after a hyphen or apostrophe ("mary-jane o'brien" -> "Mary-Jane O'Brien"). Mixed case such as McDonald is
    left as typed."""
    words = []
    for word in name.split(" "):
        if word.islower() or word.isupper():
            word = "".join(p[:1].upper() + p[1:].lower() for p in re.split(r"([-'\u2019.])", word))
        words.append(word)
    return " ".join(words)


class ResidenceSelect(forms.Select):
    """Each country carries its code and an example number, so the mobile box can show them (site.js)."""

    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        c = phones.COUNTRIES.get(value)
        if c:
            option["attrs"].update({"data-dial": "+" + c["dial"], "data-example": c["example"]})
        return option


class EnquiryForm(forms.ModelForm):
    """The enquiry form: on a study area page (the area is fixed, the student picks a level) and the general
    "Ask a counsellor" page (area and level both optional). Programs aren't listed on the site (decided)."""

    website = forms.CharField(required=False, label="Leave this empty")  # honeypot: people never see it
    residence = forms.ChoiceField(label="Country of residence", widget=ResidenceSelect(attrs={"data-residence": ""}))
    citizenship = forms.ChoiceField(label="Country of citizenship")

    class Meta:
        model = Enquiry
        fields = ["full_name", "email", "residence", "phone", "citizenship", "field", "level", "education", "english", "message"]
        labels = {"full_name": "Full name (as in your passport)", "phone": "Mobile number",
                  "field": "What would you like to study? (optional)", "level": "Study level (optional)",
                  "education": "Highest qualification (optional)", "english": "English test and score (optional)",
                  "message": "Anything else? (optional)"}
        widgets = {
            "full_name": forms.TextInput(attrs={"autocomplete": "name", "autocapitalize": "words", "maxlength": 120,
                                                "data-name": NAME_BROWSER_RE, "data-name-error": NAME_ERROR}),
            "email": forms.EmailInput(attrs={"autocomplete": "email", "data-email": EMAIL_RE.pattern,
                                             "data-email-error": EMAIL_ERROR, "maxlength": 254}),
            "phone": forms.TextInput(attrs={"autocomplete": "tel-national", "inputmode": "tel", "data-phone": ""}),
            "education": forms.TextInput(attrs={"placeholder": "For example Class XII, 2025"}),
            "english": forms.TextInput(attrs={"placeholder": "IELTS 6.5, or taught in English"}),
            "message": forms.Textarea(attrs={"rows": 3, "placeholder": "For example a question about a college or course"}),
        }

    def __init__(self, *args, area=None, area_levels=None, fields=None, levels=None, initial_level="", **kwargs):
        """area: the study area of the page (fixed); area_levels: [(value, label)] offered there.
        fields / levels: the choices on the general form (areas and levels that have programs)."""
        super().__init__(*args, **kwargs)
        self.area = area
        self.fields["residence"].choices = [("", "Select country")] + phones.residence_choices()
        self.fields["citizenship"].choices = [("", "Select country")] + phones.residence_choices()
        self.phone_country = phones.COUNTRIES.get(self.data.get("residence") if self.is_bound else None)
        self.fields["phone"].widget.attrs["placeholder"] = (self.phone_country or {}).get("example", "Choose your country first")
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

    def clean(self):
        data = super().clean()
        if "phone" in data and data.get("residence"):
            try:
                data["phone"] = phones.clean_mobile(data["residence"], data["phone"])
            except ValidationError as e:
                self.add_error("phone", e)
        elif "phone" in data:
            data.pop("phone")  # choose the country first; its own error is shown
        return data

    def clean_email(self):
        value = (self.cleaned_data.get("email") or "").strip().lower()
        if len(value) > 254 or not EMAIL_RE.match(value):
            raise ValidationError(EMAIL_ERROR)
        return value

    def clean_citizenship(self):
        """Saved as the country's name ("Other" for Other country)."""
        iso = self.cleaned_data.get("citizenship")
        return phones.COUNTRIES[iso]["name"] if iso in phones.COUNTRIES else "Other"

    def clean_full_name(self):
        name = " ".join(self.cleaned_data["full_name"].split())
        if re.search(r"https?://|www\.", name, re.I) or not NAME_RE.match(name):
            raise ValidationError(NAME_ERROR)
        if sum(ch.isalpha() for ch in name) < 2:
            raise ValidationError("Enter your full name.")
        return tidy_name(name)

    def clean_message(self):
        text = self.cleaned_data.get("message", "")
        if len(re.findall(r"https?://", text)) > 2:
            raise ValidationError("Please remove the links from your message.")
        return text

    def save(self, commit=True):
        enquiry = super().save(commit=False)
        iso = self.cleaned_data.get("residence")
        enquiry.residence = phones.COUNTRIES[iso]["name"] if iso in phones.COUNTRIES else "Other"
        if self.area:
            enquiry.field = self.area
        if commit:
            enquiry.save()
        return enquiry
