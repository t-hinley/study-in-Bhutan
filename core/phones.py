"""Country of residence and mobile numbers on the enquiry form.

The student chooses their country of residence; the mobile box then shows that country's code (+61 for Australia),
so they type only their own number. A number typed with + is taken as given (they may use another country's mobile).
Country list and mobile rules copied from SD Education's core/validators.py (keep them the same)."""
import re

from django.core.exceptions import ValidationError

# (ISO code, name, dial code, regex for the number without the country code and without a leading 0,
#  leading 0 is dropped, example, plain-words rule, most digits)
_COUNTRIES = [
    ("BT", "Bhutan", "975", r"(?:17|77)\d{6}", False, "17 123 456", "8 digits starting with 17 or 77", 8),
    ("NP", "Nepal", "977", r"9[678]\d{8}", True, "98 1234 5678", "10 digits starting with 96, 97 or 98", 10),
    ("IN", "India", "91", r"[6-9]\d{9}", True, "98765 43210", "10 digits starting with 6, 7, 8 or 9", 10),
    ("BD", "Bangladesh", "880", r"1[3-9]\d{8}", True, "1712 345678", "10 digits starting with 13 to 19 (after the 0)", 10),
    ("LK", "Sri Lanka", "94", r"7\d{8}", True, "71 234 5678", "9 digits starting with 7 (after the 0)", 9),
    ("PK", "Pakistan", "92", r"3\d{9}", True, "301 2345678", "10 digits starting with 3 (after the 0)", 10),
    ("MV", "Maldives", "960", r"[79]\d{6}", False, "771 2345", "7 digits starting with 7 or 9", 7),
    ("AU", "Australia", "61", r"4\d{8}", True, "412 345 678", "9 digits starting with 4 (after the 0)", 9),
    ("NZ", "New Zealand", "64", r"2\d{7,9}", True, "21 123 4567", "8 to 10 digits starting with 2 (after the 0)", 10),
    ("TH", "Thailand", "66", r"[689]\d{8}", True, "81 234 5678", "9 digits starting with 6, 8 or 9 (after the 0)", 9),
    ("SG", "Singapore", "65", r"[89]\d{7}", False, "8123 4567", "8 digits starting with 8 or 9", 8),
    ("MY", "Malaysia", "60", r"1\d{8,9}", True, "12 345 6789", "9 or 10 digits starting with 1 (after the 0)", 10),
    ("ID", "Indonesia", "62", r"8\d{8,11}", True, "812 3456 7890", "9 to 12 digits starting with 8 (after the 0)", 12),
    ("PH", "Philippines", "63", r"9\d{9}", True, "917 123 4567", "10 digits starting with 9 (after the 0)", 10),
    ("VN", "Vietnam", "84", r"[35789]\d{8}", True, "91 234 5678", "9 digits starting with 3, 5, 7, 8 or 9 (after the 0)", 9),
    ("CN", "China", "86", r"1[3-9]\d{9}", False, "139 1234 5678", "11 digits starting with 13 to 19", 11),
    ("HK", "Hong Kong", "852", r"[569]\d{7}", False, "5123 4567", "8 digits starting with 5, 6 or 9", 8),
    ("JP", "Japan", "81", r"[789]0\d{8}", True, "90 1234 5678", "10 digits starting with 70, 80 or 90 (after the 0)", 10),
    ("KR", "South Korea", "82", r"1\d{8,9}", True, "10 1234 5678", "9 or 10 digits starting with 1 (after the 0)", 10),
    ("AE", "United Arab Emirates", "971", r"5\d{8}", True, "50 123 4567", "9 digits starting with 5 (after the 0)", 9),
    ("SA", "Saudi Arabia", "966", r"5\d{8}", True, "51 234 5678", "9 digits starting with 5 (after the 0)", 9),
    ("QA", "Qatar", "974", r"[3567]\d{7}", False, "3312 3456", "8 digits starting with 3, 5, 6 or 7", 8),
    ("KW", "Kuwait", "965", r"[569]\d{7}", False, "5012 3456", "8 digits starting with 5, 6 or 9", 8),
    ("OM", "Oman", "968", r"[79]\d{7}", False, "9212 3456", "8 digits starting with 7 or 9", 8),
    ("BH", "Bahrain", "973", r"[36]\d{7}", False, "3600 1234", "8 digits starting with 3 or 6", 8),
    ("GB", "United Kingdom", "44", r"7\d{9}", True, "7123 456789", "10 digits starting with 7 (after the 0)", 10),
    ("IE", "Ireland", "353", r"8[35-9]\d{7}", True, "85 123 4567", "9 digits starting with 83, 85, 86, 87 or 89 (after the 0)", 9),
    ("DE", "Germany", "49", r"1[5-7]\d{8,9}", True, "151 2345 6789", "10 or 11 digits starting with 15, 16 or 17 (after the 0)", 11),
    ("FR", "France", "33", r"[67]\d{8}", True, "6 12 34 56 78", "9 digits starting with 6 or 7 (after the 0)", 9),
    ("IT", "Italy", "39", r"3\d{8,9}", False, "312 345 6789", "9 or 10 digits starting with 3", 10),
    ("ES", "Spain", "34", r"[67]\d{8}", False, "612 345 678", "9 digits starting with 6 or 7", 9),
    ("NL", "Netherlands", "31", r"6\d{8}", True, "6 12345678", "9 digits starting with 6 (after the 0)", 9),
    ("CH", "Switzerland", "41", r"7[5-9]\d{7}", True, "78 123 45 67", "9 digits starting with 75 to 79 (after the 0)", 9),
    ("SE", "Sweden", "46", r"7\d{8}", True, "70 123 45 67", "9 digits starting with 7 (after the 0)", 9),
    ("US", "United States", "1", r"[2-9]\d{2}[2-9]\d{6}", False, "415 555 2671", "10 digits (area code 2-9, then the number)", 10),
    ("CA", "Canada", "1", r"[2-9]\d{2}[2-9]\d{6}", False, "416 555 0123", "10 digits (area code 2-9, then the number)", 10),
    ("ZA", "South Africa", "27", r"[6-8]\d{8}", True, "82 123 4567", "9 digits starting with 6, 7 or 8 (after the 0)", 9),
    ("NG", "Nigeria", "234", r"[789]\d{9}", True, "802 123 4567", "10 digits starting with 7, 8 or 9 (after the 0)", 10),
    ("KE", "Kenya", "254", r"[17]\d{8}", True, "712 345 678", "9 digits starting with 1 or 7 (after the 0)", 9),
]
OTHER = "OTHER"
COUNTRIES = {iso: {"name": n, "dial": d, "rx": re.compile(rf"^{rx}$"), "trunk0": t, "example": ex, "hint": hint}
             for iso, n, d, rx, t, ex, hint, _mx in _COUNTRIES}
# Shown first (where most of our students live), then A to Z, then "Other country".
POPULAR = ["IN", "BD", "NP", "AU"]
INTERNATIONAL_HELP = "Start with + and your country code, for example +61 412 345 678 or +91 98765 43210."


def residence_choices():
    popular = [(i, COUNTRIES[i]["name"]) for i in POPULAR]
    rest = sorted(((i, c["name"]) for i, c in COUNTRIES.items() if i not in POPULAR), key=lambda x: x[1])
    return popular + rest + [(OTHER, "Other country")]


def clean_international(value):
    """A number with its country code: return +digits."""
    raw = (value or "").strip()
    if not re.fullmatch(r"\+?[\d\s().-]+", raw):
        raise ValidationError("Use numbers only. " + INTERNATIONAL_HELP)
    digits = re.sub(r"\D", "", raw)
    if raw.startswith("00"):
        digits = digits[2:]
    elif not raw.startswith("+"):
        raise ValidationError(INTERNATIONAL_HELP)
    if not 8 <= len(digits) <= 15 or len(set(digits)) == 1:
        raise ValidationError("That number doesn't look right. " + INTERNATIONAL_HELP)
    return "+" + digits


def clean_mobile(iso, value):
    """The mobile number typed next to the country of residence's code: return the full number (+61412345678)."""
    raw = (value or "").strip()
    if iso not in COUNTRIES or raw.startswith(("+", "00")):
        return clean_international(raw)
    c = COUNTRIES[iso]
    if not re.fullmatch(r"[\d\s().-]+", raw):
        raise ValidationError("Use numbers only.")
    digits = re.sub(r"\D", "", raw)
    if c["trunk0"] and digits.startswith("0"):
        digits = digits[1:]
    if not c["rx"].match(digits):
        raise ValidationError(f"That doesn't look like a mobile number in {c['name']}. It should be {c['hint']}, "
                              f"for example {c['example']}. Using another country's mobile? Start with + and its code.")
    return "+" + c["dial"] + digits
