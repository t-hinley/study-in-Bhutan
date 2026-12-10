"""Fixed wording for the pages, and contact details from .env (anything left empty is hidden)."""

import os
import re


def _env(name, default=""):
    return os.environ.get(name, default).strip()


def _tel(display):
    digits = re.sub(r"[^\d+]", "", display)
    return digits


_PHONE = _env("BUSINESS_PHONE")
CONTACT = {
    "email": _env("BUSINESS_EMAIL"),
    "phone_display": _PHONE,
    "phone_tel": _tel(_PHONE),
    "address": _env("BUSINESS_ADDRESS", "Thimphu, Bhutan"),
    "operator": _env("SITE_OPERATOR"),  # who runs the site, e.g. "SD Education Pty Ltd" (shown in the footer)
}

WHY = [
    ("Taught in English", "English is the language of instruction in Bhutan's universities and colleges, so you can "
     "start your degree without learning a new language first. You'll pick up some Dzongkha along the way."),
    ("A country built on wellbeing", "Gross National Happiness guides national policy. Students in business, "
     "education, environment and public policy study it as a working model, not a slogan."),
    ("A living lab for the environment", "The constitution requires most of the country to stay forested, and Bhutan "
     "absorbs more carbon than it emits. Field work in climate, forestry, hydropower and mountain farming starts "
     "close to campus."),
    ("Small classes, real attention", "Colleges are compact and often residential. Lecturers know students by name, "
     "and it is easy to find a mentor for research or a project."),
    ("Culture you live, not visit", "Dzongs, monasteries, archery matches and tshechu festivals are part of ordinary "
     "life. Studying here gives you time to understand them, which a short trip never does."),
    ("Calm, safe and welcoming", "Towns are small and people are known for their courtesy. Many students find it an "
     "easy place to settle, focus and make friends from across South Asia and beyond."),
]

STEPS = [
    ("Choose a program", "Compare programs, fees and intakes, and pick the one that suits you.", "#1d5fa8", "#fff"),
    ("Send your details", "Fill in the short apply form. A counsellor contacts you to check your documents.", "#f2a81d", "#2a1216"),
    ("We apply with you", "We help you prepare and send your application to the college, and keep you updated.", "#c8202f", "#fff"),
    ("Offer and entry permit", "Accept your offer, and the college helps with the student visa paperwork.", "#17803d", "#fff"),
]

VISA_GUIDE_URL = ("https://www.doi.gov.bt/wp-content/uploads/2026/05/"
                  "VisaEntry-Permit-Guideline-for-International-Students-2026.pdf")
