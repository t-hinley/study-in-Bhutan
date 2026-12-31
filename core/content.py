"""Fixed wording for the pages, and contact details from .env (anything left empty is hidden)."""

import os
import re


def _env(name, default=""):
    return os.environ.get(name, default).strip()


def _tel(display):
    digits = re.sub(r"[^\d+]", "", display)
    return digits


# The office's details (from the Study in Bhutan Facebook page, December 2026). .env can change them; a .env line left
# empty uses these.
DEFAULT_PHONE = "+975 77106892"
DEFAULT_EMAIL = "info@sdpteltd.com"
DEFAULT_ADDRESS = "Cowin Apartment, Samdrupling Demkhong, GMC, 31101, Bhutan"

_PHONE = _env("BUSINESS_PHONE") or DEFAULT_PHONE
CONTACT = {
    "email": _env("BUSINESS_EMAIL") or DEFAULT_EMAIL,
    "phone_display": _PHONE,
    "phone_tel": _tel(_PHONE),
    "address": _env("BUSINESS_ADDRESS") or DEFAULT_ADDRESS,
    "operator": _env("SITE_OPERATOR"),  # who runs the site, e.g. "SD Education Pty Ltd" (shown in the footer)
}

def _social():
    """Social media links for the footer, from .env (only https addresses; WhatsApp is a phone number). Empty = hidden."""
    out = []
    for key, name in (("facebook", "Facebook"), ("instagram", "Instagram"), ("tiktok", "TikTok"), ("youtube", "YouTube")):
        url = _env(f"SOCIAL_{key.upper()}")
        if url.startswith("https://"):
            out.append({"key": key, "name": name, "url": url})
    wa = re.sub(r"\D", "", _env("SOCIAL_WHATSAPP"))
    if len(wa) >= 8:
        out.append({"key": "whatsapp", "name": "WhatsApp", "url": f"https://wa.me/{wa}"})
    return out


SOCIAL = _social()

WHY = [
    # From RUB's international students page (FY 2026-27, as summarised on our International students page); no amounts.
    ("Affordable tuition fees", "Tuition is set as a multiple of the government scholarship rate: 1.5 times for "
     "students from SAARC countries and three times for others (Royal University of Bhutan, 2026-27). Living costs "
     "are modest too."),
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

# Icons for the "Why choose Bhutan" headings (each heading opens to its paragraph above, dropdown design B, December 2026). SVG
# paths drawn on a 24 x 24 grid, shown in yellow lines on a navy square.
WHY_ICONS = {
    "Affordable tuition fees": '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8.5" r="1.5"/>',
    "Taught in English": '<path d="M4 5h9M8.5 3v2M6 5c0 4 3 7 6 8M11 5c-1 4-4 7-7 8"/><path d="M13 21l4-9 4 9M14.5 18h5"/>',
    "A country built on wellbeing": '<path d="M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.5-7 10-7 10z"/>',
    "A living lab for the environment": '<path d="M12 21v-8M12 13c-4 0-7-3-7-8 4 0 7 3 7 8zM12 13c3 0 6-2.5 6-6.5-3.2 0-6 2.5-6 6.5z"/>',
    "Small classes, real attention": '<circle cx="9" cy="8" r="3"/><circle cx="17" cy="9" r="2.4"/><path d="M3 19c0-3.3 2.7-5.5 6-5.5s6 2.2 6 5.5M15 14.2c3 0 5.5 1.8 5.5 4.8"/>',
    "Culture you live, not visit": '<path d="M3 21h18M5 21V11h14v10M4 11l8-6 8 6M10 21v-5h4v5M12 5V3"/>',
    "Calm, safe and welcoming": '<path d="M12 3l7 3v5c0 5-3 8.5-7 10-4-1.5-7-5-7-10V6z"/><path d="M9 12l2 2 4-4"/>',
}
WHY_ICON_DEFAULT = '<path d="M5 12l4 4 10-10"/>'

STEPS = [
    ("Choose a study area", "See the levels, colleges and intakes in the area you want to study.", "#1d5fa8", "#fff"),
    ("Check the requirements", "Read the entry requirements, fees and dates for your programme on the college's own website.", "#f2a81d", "#2a1216"),
    ("Apply to the college", "Apply through the college's or university's own admission process.", "#c8202f", "#fff"),
    ("Offer and arrival", "Accept your offer. International students then arrange their student visa with the college's help.", "#17803d", "#fff"),
]

# Each university's own page for international students (by Institution slug). The home page section
# "International students" summarises RUB's page (read December 2026, fees for FY 2026-27) and links to it.
INTL_URLS = {"rub": "https://www.rub.edu.bt/international-students/"}

VISA_GUIDE_URL = ("https://www.doi.gov.bt/wp-content/uploads/2026/05/"
                  "VisaEntry-Permit-Guideline-for-International-Students-2026.pdf")


# Home page "Find your program": one tile per field of study (models.FIELDS), with a line icon (SVG inner
# markup, 24x24 viewBox, drawn with stroke="currentColor") and a colour class (.fc0-.fc7 in site.css).
FIELD_ICONS = {
    "Engineering & IT": '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4M9 9l-2 1.5L9 12M15 9l2 1.5-2 1.5"/>',
    "Architecture": '<path d="M3 21h18M5 21V10l7-6 7 6v11"/><path d="M9 21v-6h6v6"/>',
    "Business": '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2M3 13h18"/>',
    "Education": '<path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11v5c3 2.5 9 2.5 12 0v-5M22 9v6"/>',
    "Health": '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/><path d="M9 11h6M12 8v6"/>',
    "Science": '<path d="M9 3h6M10 3v6L4.5 18.5A1.7 1.7 0 0 0 6 21h12a1.7 1.7 0 0 0 1.5-2.5L14 9V3"/><path d="M7 15h10"/>',
    "Environment & agriculture": '<path d="M5 19c0-8 5-13 15-14-1 10-6 15-14 15"/><path d="M5 19l7-7"/>',
    "Humanities & culture": '<path d="M4 19V6a2 2 0 0 1 2-2h12v15H6a2 2 0 0 0-2 2"/><path d="M8 8h6M8 12h5"/>',
}


# Top menu "DGI Summer Programme" (decided December 2026): the summer programme's own website, the home page promotion's default link.
SUMMER_URL = "https://summerprogramme.dgi.edu.bt/"


# ---- Gateway sections (design option A, decided December 2026: the client's vision for Study in Bhutan as the
# one-stop gateway to education in Bhutan). One top menu item each, with a large dropdown; each has its own page
# (`/<slug>/`, views.section) listing its built-in links and its information pages (`InfoPage`, admin "Information
# pages"). Wording is general on purpose: facts go in the information pages, written by staff.
SECTIONS = [
    ("why-bhutan", "Why Bhutan", "Why students choose Bhutan, and what living and learning here is like."),
    ("study", "Study", "Colleges, study areas, the education system and scholarships in Bhutan."),
    ("plan-and-apply", "Plan & apply", "Entry requirements, how to apply, visas and arriving in Bhutan."),
    ("student-life", "Student life", "Accommodation, transport, insurance and the cost of living."),
    ("educational-tours", "Educational tours", "Study visits, exchanges, cultural immersion, research and short programmes."),
    ("partner-with-us", "Partner with us", "For Bhutanese institutions, education agents and partners around the world."),
]
SECTION_SLUGS = [s for s, _, _ in SECTIONS]

# Line icons (24 x 24, stroked) used by the sections, the home page service cards and "Useful information".
GATE_ICONS = {
    "why-bhutan": '<path d="M3 20l6-11 4 6 3-4 5 9z"/><circle cx="17" cy="6" r="2"/>',
    "study": '<path d="M3 9l9-5 9 5-9 5z"/><path d="M7 11.5v4.5c3 2 7 2 10 0v-4.5"/>',
    "plan-and-apply": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6M9 12h6M9 16h3"/>',
    "student-life": '<path d="M4 20V10l8-6 8 6v10z"/><path d="M10 20v-6h4v6"/>',
    "educational-tours": '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/>',
    "partner-with-us": '<path d="M3 12l4-4 5 3 5-3 4 4-5 5-4-2-4 2z"/>',
    "visa": '<rect x="5" y="3" width="14" height="18" rx="2"/><circle cx="12" cy="10" r="3.2"/><path d="M9 16h6"/>',
    "system": '<path d="M4 20h16M6 20V9M12 20V5M18 20v-8"/>',
    "scholarship": '<circle cx="12" cy="9" r="5"/><path d="M9 13l-2 8 5-3 5 3-2-8"/>',
    "cost": '<rect x="3" y="6" width="18" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/>',
    "insurance": '<path d="M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
    "transport": '<rect x="4" y="4" width="16" height="13" rx="3"/><path d="M4 11h16M8 20v-3M16 20v-3"/>',
    "requirements": '<path d="M9 5h10M9 12h10M9 19h10"/><path d="M4 5l1 1 2-2M4 12l1 1 2-2M4 19l1 1 2-2"/>',
    "arrival": '<path d="M2 16l20-6-3-3-7 2-5-4-2 1 3 5-4 1-2-1-1 1z"/><path d="M3 21h18"/>',
    "question": '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20.5l1.4-4.8A8 8 0 1 1 21 12z"/>',
    "news": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 8h10M7 12h10M7 16h6"/>',
    "event": '<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
    "story": '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20.5l1.4-4.8A8 8 0 1 1 21 12z"/><path d="M8.5 11h7M8.5 14h4"/>',
    "page": '<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
}

# Home page service cards (the client's six areas): (title, line, section, information page slug or "").
# A card with a page slug opens that page once it is on the website, else its section's page.
PILLARS = [
    ("Study in Bhutan", "Colleges, study areas, the education system and scholarships.", "study", ""),
    ("Plan & apply", "Entry requirements, how to apply, and what to do before and after you arrive.", "plan-and-apply", ""),
    ("Educational tours", "Study visits, exchanges, cultural immersion, research and short programmes.", "educational-tours", ""),
    ("Visa & immigration", "For international students: student visas, permits and what you need, step by step.", "plan-and-apply", "visa-and-immigration"),
    ("Student life", "Accommodation, transport, insurance and the cost of living.", "student-life", ""),
    ("Partner with us", "For Bhutanese institutions, education agents and global partners.", "partner-with-us", ""),
]
PILLAR_ICONS = {"Visa & immigration": "visa"}

# Home "Useful information" row: (label, icon, information page slug, built-in fallback or ""). Shown only when the
# page is on the website, or there is a fallback.
USEFUL = [
    ("Education system", "system", "education-system", ""),
    ("Scholarships", "scholarship", "scholarships", ""),
    ("How to apply", "plan-and-apply", "", "home#how"),
    ("Admission requirements", "requirements", "admission-requirements", ""),
    ("Student visa", "visa", "visa-and-immigration", ""),
    ("Accommodation", "student-life", "accommodation", ""),
    ("Transport", "transport", "transport", ""),
    ("Insurance", "insurance", "insurance", ""),
    ("Cost of living", "cost", "", "home#living"),
]
