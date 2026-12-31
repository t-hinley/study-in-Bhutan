"""Name and email rules (December 2026: the website form was removed; EMAIL_RE is still used by the admin's contact
correction on old enquiries)."""
import re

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
