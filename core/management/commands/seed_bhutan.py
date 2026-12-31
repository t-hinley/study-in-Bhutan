"""Royal University of Bhutan, its nine colleges and their main programs, plus the FAQs and living costs.

    python manage.py seed_bhutan            # add them (safe to run again: nothing already there is changed)
    python manage.py seed_bhutan --remove   # remove the university, colleges and their programs

Copied from the SD Education site. What each college offers is ticked from these (Admin > Colleges, "What you can
study here"); check the ticks and intakes against each college's website before going live.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import CostItem, Faq, Institution, Offering, Program

UNIVERSITY = "Royal University of Bhutan"
UNIVERSITY_ABOUT = ("Bhutan's national university. Its colleges across the country teach engineering, IT, business, "
                    "education, science, natural resources and language and culture.")
INTAKES = "Jul"
TOWNS = {
    "College of Science and Technology": "Phuentsholing", "Jigme Namgyel Engineering College": "Dewathang",
    "College of Natural Resources": "Lobesa", "Gaeddu College of Business Studies": "Gedu",
    "Paro College of Education": "Paro", "Samtse College of Education": "Samtse", "Sherubtse College": "Kanglung",
    "Gyalpozhing College of Information Technology": "Thimphu", "College of Language and Culture Studies": "Taktse",
}
FIELD = {"Engineering": "Engineering & IT", "Information Technology": "Engineering & IT", "Architecture": "Architecture",
         "Agriculture": "Environment & agriculture", "Environment": "Environment & agriculture", "Science": "Science",
         "Business": "Business", "Education": "Education", "Arts": "Humanities & culture"}
COLOURS = ["#7A3FA0", "#314799", "#1F8A7D", "#3E8E3A", "#D9771F", "#1F7FB8", "#C23B6B", "#3A5BA0", "#A0522D"]

# (college, dzongkhag, description, [(program, subject, level, duration), ...])
COLLEGES = [
    ("College of Science and Technology", "Chukha", "Engineering and architecture college in Phuentsholing.", [
        ("Bachelor of Engineering in Civil Engineering", "Engineering", "Bachelor", "4 years, full time"),
        ("Bachelor of Engineering in Electrical Engineering", "Engineering", "Bachelor", "4 years, full time"),
        ("Bachelor of Engineering in Electronics and Communication Engineering", "Engineering", "Bachelor", "4 years, full time"),
        ("Bachelor of Engineering in Information Technology", "Information Technology", "Bachelor", "4 years, full time"),
        ("Bachelor of Engineering in Instrumentation and Control Engineering", "Engineering", "Bachelor", "4 years, full time"),
        ("Bachelor of Engineering in Engineering Geology", "Engineering", "Bachelor", "4 years, full time"),
        ("Bachelor of Architecture", "Architecture", "Bachelor", "5 years, full time"),
    ]),
    ("Jigme Namgyel Engineering College", "Samdrup Jongkhar", "Engineering college in Dewathang, with diploma and degree courses.", [
        ("Bachelor of Engineering in Power Engineering", "Engineering", "Bachelor", "4 years, full time"),
        ("Bachelor of Engineering in Mechanical Engineering", "Engineering", "Bachelor", "4 years, full time"),
        ("Bachelor of Engineering in Surveying and Geoinformatics", "Engineering", "Bachelor", "4 years, full time"),
        ("Diploma in Civil Engineering", "Engineering", "Diploma", "3 years, full time"),
        ("Diploma in Electrical Engineering", "Engineering", "Diploma", "3 years, full time"),
        ("Diploma in Mechanical Engineering", "Engineering", "Diploma", "3 years, full time"),
    ]),
    ("College of Natural Resources", "Punakha", "Agriculture, forestry, animal science and environment college in Lobesa.", [
        ("Bachelor of Science in Agriculture", "Agriculture", "Bachelor", "4 years, full time"),
        ("Bachelor of Science in Animal Science", "Agriculture", "Bachelor", "4 years, full time"),
        ("Bachelor of Science in Forestry", "Environment", "Bachelor", "4 years, full time"),
        ("Bachelor of Science in Sustainable Development", "Environment", "Bachelor", "4 years, full time"),
        ("Bachelor of Science in Food Science and Technology", "Science", "Bachelor", "4 years, full time"),
        ("Master of Science in Natural Resources Management", "Environment", "Master", "2 years, full time"),
        # On RUB's programme list (rub.edu.bt, December 2026); duration not given there: check with CNR.
        ("Doctor of Philosophy in Climate Studies", "Environment", "PhD", ""),
    ]),
    ("Gaeddu College of Business Studies", "Chukha", "Business college in Gedu.", [
        ("Bachelor of Business Administration", "Business", "Bachelor", "3 years, full time"),
        ("Bachelor of Commerce", "Business", "Bachelor", "3 years, full time"),
        ("Master of Business Administration", "Business", "Master", "2 years, full time"),
    ]),
    ("Paro College of Education", "Paro", "Teacher education college in Paro.", [
        ("Bachelor of Education (Primary)", "Education", "Bachelor", "4 years, full time"),
        ("Bachelor of Education (Secondary)", "Education", "Bachelor", "4 years, full time"),
        ("Postgraduate Diploma in Education", "Education", "Graduate", "1 year, full time"),
        ("Master of Education", "Education", "Master", "2 years"),
    ]),
    ("Samtse College of Education", "Samtse", "Teacher education college in Samtse.", [
        ("Bachelor of Education (Primary)", "Education", "Bachelor", "4 years, full time"),
        ("Bachelor of Education (Secondary)", "Education", "Bachelor", "4 years, full time"),
        ("Postgraduate Diploma in Education", "Education", "Graduate", "1 year, full time"),
        ("Master of Education", "Education", "Master", "2 years"),
    ]),
    ("Sherubtse College", "Trashigang", "Arts and science college in Kanglung, the oldest college in Bhutan.", [
        ("Bachelor of Science in Life Science", "Science", "Bachelor", "3 years, full time"),
        ("Bachelor of Science in Physical Science", "Science", "Bachelor", "3 years, full time"),
        ("Bachelor of Science in Computer Science", "Information Technology", "Bachelor", "3 years, full time"),
        ("Bachelor of Science in Mathematics", "Science", "Bachelor", "3 years, full time"),
        ("Bachelor of Arts in English", "Arts", "Bachelor", "3 years, full time"),
        ("Bachelor of Arts in Economics", "Arts", "Bachelor", "3 years, full time"),
        ("Bachelor of Arts in Political Science and Sociology", "Arts", "Bachelor", "3 years, full time"),
    ]),
    ("Gyalpozhing College of Information Technology", "Thimphu", "Information technology college.", [
        ("Bachelor of Science in Computer Science", "Information Technology", "Bachelor", "4 years, full time"),
        ("Bachelor of Science in Information Technology", "Information Technology", "Bachelor", "4 years, full time"),
    ]),
    ("College of Language and Culture Studies", "Trongsa", "Language and culture college in Taktse.", [
        ("Bachelor of Arts in Language and Literature", "Arts", "Bachelor", "3 years, full time"),
        ("Bachelor of Arts in Bhutan and Himalayan Studies", "Arts", "Bachelor", "3 years, full time"),
    ]),
]

# Short names and websites
SHORT = {
    UNIVERSITY: ("RUB", "https://www.rub.edu.bt"),
    "College of Science and Technology": ("CST", "https://www.cst.edu.bt"),
    "Jigme Namgyel Engineering College": ("JNEC", "https://www.jnec.edu.bt"),
    "College of Natural Resources": ("CNR", "https://www.cnr.edu.bt"),
    "Gaeddu College of Business Studies": ("GCBS", "https://www.gcbs.edu.bt"),
    "Paro College of Education": ("PCE", "https://www.pce.edu.bt"),
    "Samtse College of Education": ("SCE", "https://www.sce.edu.bt"),
    "Sherubtse College": ("Sherubtse", "https://www.sherubtse.edu.bt"),
    "Gyalpozhing College of Information Technology": ("GCIT", "https://www.gcit.edu.bt"),
    "College of Language and Culture Studies": ("CLCS", "https://www.tchs.edu.bt/academics"),
}

FAQ_CATEGORY = {"Do I need to speak Dzongkha?": "studying", "When are the intakes?": "applying",
                "Can I work while studying?": "visa", "Does it cost anything to apply through you?": "applying",
                "Are there scholarships?": "costs"}
FAQS = [
    ("Do I need to speak Dzongkha?", "No. Teaching is in English. Some colleges offer Dzongkha classes, and learning a "
     "few phrases is appreciated."),
    ("When are the intakes?", "Most degree programs start in July, with some in February. Each program page shows its "
     "intakes and deadline once confirmed by the college."),
    ("Can I work while studying?", "Check the current immigration guideline. Student entry permits are generally for "
     "study only."),
    ("Does it cost anything to apply through you?", "No. Our help with choosing a program and applying is free."),
    ("Are there scholarships?", "Some government and partner scholarships exist for students from specific countries. "
     "Ask our team what you may be eligible for."),
]
# Rough monthly guides in Nu. (the earlier US$ guides at about Nu. 85 to the dollar, rounded); check with colleges.
COSTS = [("Hostel room on campus", 5000, 10000), ("Shared flat in Thimphu", 12500, 25000), ("Food", 10000, 17000),
         ("Local transport", 1300, 3400), ("Phone and data", 850, 1700), ("Books and supplies", 1700, 3400)]


class Command(BaseCommand):
    help = "Add Royal University of Bhutan, its colleges and programs, FAQs and living costs (--remove to undo)."

    def add_arguments(self, parser):
        parser.add_argument("--remove", action="store_true")

    @transaction.atomic
    def handle(self, *args, **opts):
        names = [c[0] for c in COLLEGES]
        if opts["remove"]:
            insts = Institution.objects.filter(name__in=[UNIVERSITY, *names])
            n = Program.objects.filter(institution__in=insts).delete()[0]
            Institution.objects.filter(name__in=names).delete()
            Institution.objects.filter(name=UNIVERSITY).delete()
            self.stdout.write(self.style.SUCCESS(f"Removed the university, its colleges and {n} programs."))
            return
        short, url = SHORT[UNIVERSITY]
        uni, _ = Institution.objects.get_or_create(name=UNIVERSITY, defaults={
            "short_name": short, "website_url": url, "description": UNIVERSITY_ABOUT, "town": "Thimphu",
            "district": "Thimphu", "sort_order": 10})
        added = 0
        for i, (name, district, about, programs) in enumerate(COLLEGES):
            short, url = SHORT[name]
            college, _ = Institution.objects.get_or_create(name=name, defaults={
                "short_name": short, "website_url": url, "description": about, "parent": uni,
                "town": TOWNS.get(name, ""), "district": district, "colour": COLOURS[i % len(COLOURS)],
                "sort_order": 20 + i})
            for title, subject, level, duration in programs:
                _, created = Program.objects.get_or_create(institution=college, name=title, defaults={
                    "level": level, "field": FIELD.get(subject, "Science"), "duration": duration, "intakes": INTAKES})
                added += created
                Offering.objects.get_or_create(institution=college, field=FIELD.get(subject, "Science"), level=level)
            if not college.intakes:
                college.intakes = INTAKES
                college.save(update_fields=["intakes"])
        for n, (q, a) in enumerate(FAQS):
            Faq.objects.get_or_create(question=q, defaults={"answer": a, "sort_order": 10 * (n + 1),
                                                            "category": FAQ_CATEGORY.get(q, "studying")})
        for n, (item, nu_from, nu_to) in enumerate(COSTS):
            CostItem.objects.get_or_create(item=item, defaults={"nu_from": nu_from, "nu_to": nu_to,
                                                                "sort_order": 10 * (n + 1)})
        self.stdout.write(self.style.SUCCESS(
            f"Added {added} programs. Check each college's ticks and intakes in Admin > Colleges before going live."))
