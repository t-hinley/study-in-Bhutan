from datetime import date, timedelta
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import Enquiry, Institution, Program, parse_intakes

STATIC = {"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
          "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
PERSON = {"full_name": "Ana Ruiz", "email": "ana@example.com", "residence": "ES", "phone": "+34 612 345 678",
          "citizenship": "ES"}


@override_settings(STORAGES=STATIC, ENQUIRY_NOTIFICATION_EMAILS=["team@example.com"])
class SiteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.uni = Institution.objects.create(name="Royal University of Bhutan", short_name="RUB")
        cls.cst = Institution.objects.create(name="College of Science and Technology", short_name="CST",
                                             parent=cls.uni, town="Phuentsholing")
        cls.rtc = Institution.objects.create(name="Royal Thimphu College", short_name="RTC", town="Thimphu")
        cls.civil = Program.objects.create(institution=cls.cst, name="Bachelor of Engineering in Civil Engineering",
                                           level="Bachelor", field="Engineering & IT", fee_usd=4800,
                                           intakes="Jul 2099 | open", apply_by=date(2099, 5, 15))
        cls.ba = Program.objects.create(institution=cls.rtc, name="BA in Political Science", level="Bachelor",
                                        field="Humanities & culture", fee_usd=3200, apply_by=date(2099, 3, 1))
        cls.hidden = Program.objects.create(institution=cls.rtc, name="Old diploma", level="Diploma",
                                            field="Business", is_active=False)

    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_pages_load(self):
        for url in ("/", "/programs/", self.civil.get_absolute_url(), self.uni.get_absolute_url(), "/apply/",
                    "/privacy/", "/sitemap.xml", "/robots.txt"):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.civil.get_absolute_url(), "/programs/engineering-it/")  # its study area
        self.assertEqual(self.client.get("/programs/business/").status_code, 404)  # only a hidden program there
        sitemap = self.client.get("/sitemap.xml").content.decode()
        self.assertIn("/programs/engineering-it/", sitemap)
        self.assertNotIn(self.civil.slug, sitemap)

    def test_dropdowns_use_our_list(self):
        # Same dropdown design as SD Education: dropdown.js replaces the browser's list on the website.
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, "core/dropdown.js"); self.assertContains(r, "core/dropdown.css")
        self.assertContains(r, "core/checkbox.css")

    def test_slugs_use_short_name(self):
        self.assertEqual(self.civil.slug, "cst-bachelor-of-engineering-in-civil-engineering")
        self.assertEqual(self.uni.slug, "rub")

    # ---- Study areas instead of program lists (decided: no program names on the website) ----
    def test_home_shows_study_area_tiles_not_programs(self):
        r = self.client.get("/")
        self.assertContains(r, 'class="ftile fc0"')  # Engineering & IT, the first area
        self.assertContains(r, 'href="/programs/engineering-it/"')
        self.assertContains(r, 'href="/programs/humanities-culture/"')
        self.assertNotContains(r, "/programs/health/")  # no programs in that area
        self.assertNotContains(r, "/programs/business/")  # only a hidden program there
        self.assertContains(r, "Not sure yet?")
        self.assertContains(r, '<select name="field"')  # hero: choose an area, not a text search
        self.assertNotContains(r, 'name="q"')
        self.assertNotContains(r, self.civil.name)
        self.assertNotContains(r, self.ba.name)

    def test_study_areas_page(self):
        r = self.client.get("/programs/")
        self.assertContains(r, "What would you like to study?")
        self.assertContains(r, 'href="/programs/engineering-it/"')
        self.assertNotContains(r, self.civil.name)
        self.assertContains(r, "Study areas</a>")  # top menu

    def test_search_and_old_links_go_to_the_area(self):
        self.assertRedirects(self.client.get("/programs/", {"field": "Engineering & IT"}), "/programs/engineering-it/",
                             status_code=301, fetch_redirect_response=False)
        self.assertRedirects(self.client.get("/programs/", {"field": "Engineering & IT", "level": "Bachelor"}),
                             "/programs/engineering-it/?level=Bachelor", fetch_redirect_response=False)
        # An old program address moves permanently to its study area.
        self.assertRedirects(self.client.get("/programs/" + self.civil.slug + "/"), "/programs/engineering-it/",
                             status_code=301, fetch_redirect_response=False)
        self.assertEqual(self.client.get("/programs/no-such-thing/").status_code, 404)

    def test_area_page(self):
        r = self.client.get("/programs/engineering-it/")
        self.assertContains(r, "<h1 class=\"pageh\">Engineering &amp; IT</h1>", html=False)
        self.assertContains(r, "College of Science and Technology")  # where you can study it
        self.assertContains(r, "Intake: Jul 2099")
        self.assertContains(r, "at Bachelor&#x27;s level")
        self.assertNotContains(r, self.civil.name)  # no program names
        self.assertNotContains(r, 'name="field"')  # the area is fixed on this form
        self.assertContains(r, "Humanities &amp; culture")  # other study areas
        r = self.client.get("/programs/engineering-it/", {"level": "Bachelor"})
        self.assertContains(r, '<option value="Bachelor" selected>')

    def test_area_enquiry_saves_area_and_level(self):
        r = self.client.post("/programs/engineering-it/", {**PERSON, "level": "Bachelor"})
        self.assertRedirects(r, reverse("core:thanks"), fetch_redirect_response=False)
        e = Enquiry.objects.get()
        self.assertEqual((e.field, e.level, e.phone), ("Engineering & IT", "Bachelor", "+34612345678"))
        self.assertIsNone(e.program)
        self.assertEqual([m.to for m in mail.outbox], [["team@example.com"], ["ana@example.com"]])
        self.assertIn("Engineering & IT (Bachelor's)", mail.outbox[0].subject)
        self.assertIn("Study area: Engineering & IT", mail.outbox[0].body)
        self.assertIn("about Engineering & IT (Bachelor's)", mail.outbox[1].body)
        r = self.client.get(reverse("core:thanks"))
        self.assertContains(r, "You asked about <b>Engineering &amp; IT (Bachelor&#x27;s)</b>", html=False)
        self.assertRedirects(self.client.get(reverse("core:thanks")), reverse("core:home"))  # shown once

    def test_area_enquiry_checks_phone_and_level(self):
        r = self.client.post("/programs/engineering-it/", {**PERSON, "phone": "0412 345 678", "level": "Master"})
        self.assertEqual(r.status_code, 400)
        self.assertContains(r, "mobile number in Spain", status_code=400)
        self.assertContains(r, "Select a valid choice", status_code=400)  # no Master's in this area
        self.assertFalse(Enquiry.objects.exists())
        self.assertRedirects(self.client.post("/programs/engineering-it/", PERSON), reverse("core:thanks"),
                             fetch_redirect_response=False)
        self.assertEqual(Enquiry.objects.get().level, "")  # Not sure yet

    def test_no_program_counts_and_college_website_links(self):
        # Decided: no program counts; students explore programs on each college's own website, then enquire here.
        import re
        for url in ("/", "/programs/", "/programs/engineering-it/", self.uni.get_absolute_url(), self.cst.get_absolute_url()):
            html = self.client.get(url).content.decode()
            self.assertIsNone(re.search(r"\d+</b>? programs?\b", html), url)
        self.cst.website_url = "https://www.cst.example"; self.cst.save()
        r = self.client.get("/programs/engineering-it/")
        self.assertContains(r, 'class="iweb" href="https://www.cst.example" target="_blank" rel="noopener"')
        self.assertContains(r, "Programs on the CST website")
        r = self.client.get(self.cst.get_absolute_url())
        self.assertContains(r, "Explore programs on the CST website")
        self.assertNotContains(r, "Study areas and levels")  # no line under "What you can study here"

    def test_university_page_shows_study_areas(self):
        r = self.client.get(self.uni.get_absolute_url())
        self.assertContains(r, "College of Science and Technology")
        self.assertContains(r, 'class="ihero"')
        self.assertContains(r, "<b>1</b> college")
        self.assertContains(r, "View college")
        self.assertContains(r, "What you can study at RUB")
        self.assertContains(r, 'href="#study"')  # the university page keeps its button
        self.assertContains(r, 'href="/programs/engineering-it/"')
        self.assertContains(r, 'class="smx-yes"')
        self.assertNotContains(r, self.civil.name)
        self.assertContains(r, "Interested in RUB?")

    def test_college_page_shows_study_areas(self):
        r = self.client.get(self.rtc.get_absolute_url())
        self.assertContains(r, "What you can study here")
        self.assertNotContains(r, 'href="#study"')  # no "What you can study" button on a college page
        self.assertContains(r, "Humanities &amp; culture")
        self.assertNotContains(r, self.ba.name)
        self.assertNotContains(r, "Business")  # its only Business program is hidden

    def test_country_of_residence_gives_the_mobile_code(self):
        # Country of residence comes before the mobile number; its code is shown, so the student types only the number.
        r = self.client.get("/programs/engineering-it/")
        html = r.content.decode()
        self.assertLess(html.index('name="residence"'), html.index('name="phone"'))
        self.assertContains(r, '<option value="AU" data-dial="+61" data-example="412 345 678">Australia</option>', html=False)
        self.client.post("/apply/", {**PERSON, "residence": "AU", "phone": "0412 345 678"})
        e = Enquiry.objects.get()
        self.assertEqual((e.residence, e.phone), ("Australia", "+61412345678"))
        self.assertIn("Country of residence: Australia", mail.outbox[0].body)
        # A number typed with + is kept (another country's mobile), "Other country" needs the code.
        self.client.post("/apply/", {**PERSON, "email": "b@example.com", "residence": "AU", "phone": "+91 98765 43210"})
        self.assertEqual(Enquiry.objects.get(email="b@example.com").phone, "+919876543210")
        r = self.client.post("/apply/", {**PERSON, "email": "c@example.com", "residence": "OTHER", "phone": "11 91234 5678"})
        self.assertContains(r, "Start with + and your country code", status_code=400)
        self.client.post("/apply/", {**PERSON, "email": "c@example.com", "residence": "OTHER", "phone": "+55 11 91234 5678"})
        self.assertEqual(Enquiry.objects.get(email="c@example.com").residence, "Other")
        r = self.client.post("/apply/", {**PERSON, "email": "d@example.com", "residence": ""})
        self.assertContains(r, "This field is required", status_code=400)
        r = self.client.post("/apply/", {**PERSON, "email": "d@example.com", "residence": "AU", "phone": "0312 345 678"})
        self.assertContains(r, "mobile number in Australia", status_code=400)

    def test_citizenship_is_a_dropdown(self):
        r = self.client.get("/apply/")
        self.assertContains(r, '<select name="citizenship"')
        self.assertContains(r, '<option value="IN">India</option>', html=False)
        self.client.post("/apply/", PERSON)
        self.assertEqual(Enquiry.objects.get().citizenship, "Spain")
        self.client.post("/apply/", {**PERSON, "email": "b@example.com", "citizenship": "OTHER"})
        self.assertEqual(Enquiry.objects.get(email="b@example.com").citizenship, "Other")
        r = self.client.post("/apply/", {**PERSON, "email": "c@example.com", "citizenship": "Narnia"})
        self.assertContains(r, "Select a valid choice", status_code=400)

    def test_email_is_checked(self):
        for bad in ("ana@example", "ana@@example.com", "ana..ruiz@example.com", "ana@example.c0m", ".ana@example.com",
                    "ana @example.com"):
            r = self.client.post("/apply/", {**PERSON, "email": bad})
            self.assertContains(r, "Enter a valid email address", status_code=400, msg_prefix=bad)
        self.assertFalse(Enquiry.objects.exists())
        self.client.post("/apply/", {**PERSON, "email": " Ana.Ruiz+uni@Mail.Example.com "})
        self.assertEqual(Enquiry.objects.get().email, "ana.ruiz+uni@mail.example.com")
        self.assertContains(self.client.get("/apply/"), 'data-email="')  # the browser checks the same pattern

    def test_name_is_checked_and_tidied(self):
        from core.forms import tidy_name
        self.assertEqual(tidy_name("karma dorji wangmo"), "Karma Dorji Wangmo")
        self.assertEqual(tidy_name("KARMA DORJI"), "Karma Dorji")
        self.assertEqual(tidy_name("mary-jane o'brien"), "Mary-Jane O'Brien")
        self.assertEqual(tidy_name("ronald McDonald"), "Ronald McDonald")  # mixed case stays as typed
        for bad in ("Ana 2", "Ana_Ruiz", "Ana@Ruiz", "www.spam.com", "Ana--Ruiz", "-Ana"):
            r = self.client.post("/apply/", {**PERSON, "full_name": bad})
            self.assertContains(r, "Use letters only", status_code=400, msg_prefix=bad)
        self.assertFalse(Enquiry.objects.exists())
        self.client.post("/apply/", {**PERSON, "full_name": "  josé   maría d. souza "})
        self.assertEqual(Enquiry.objects.get().full_name, "José María D. Souza")
        for ok, email in (("कर्मा दोर्जी", "b@example.com"), ("ཀརྨ་", "c@example.com")):
            r = self.client.post("/apply/", {**PERSON, "full_name": ok, "email": email})
            self.assertEqual(r.status_code, 302, ok)

    def test_general_enquiry(self):
        self.client.post("/apply/", {**PERSON, "message": "Which college is best for IT?"})
        e = Enquiry.objects.get()
        self.assertIsNone(e.program)
        self.assertIn("General enquiry", mail.outbox[0].subject)
        # Study area and level are optional choices on the general form, and can be filled in from the address.
        self.assertContains(self.client.get("/apply/", {"field": "Engineering & IT"}),
                            '<option value="Engineering &amp; IT" selected>')
        self.client.post("/apply/", {**PERSON, "email": "b@example.com", "field": "Humanities & culture"})
        self.assertEqual(Enquiry.objects.get(email="b@example.com").subject, "Humanities & culture")

    def test_honeypot_saves_nothing(self):
        r = self.client.post("/apply/", {**PERSON, "website": "spam"})
        self.assertRedirects(r, reverse("core:thanks"), fetch_redirect_response=False)
        self.assertFalse(Enquiry.objects.exists())
        self.assertEqual(mail.outbox, [])

    @override_settings(FORM_LIMIT_PER_HOUR=2)
    def test_submission_limit(self):
        from django.core.cache import cache
        cache.clear()
        for _ in range(2):
            self.client.post("/apply/", PERSON)
        r = self.client.post("/apply/", PERSON)
        self.assertEqual(r.status_code, 429)
        self.assertEqual(Enquiry.objects.count(), 2)

    def test_dashboard_and_enquiry_admin(self):
        from django.contrib.auth.models import User
        boss = User.objects.create_superuser("boss", "boss@example.com", "a-long-password-1")
        self.client.force_login(boss)
        self.client.post("/apply/", PERSON)
        self.assertContains(self.client.get(reverse("admin:index")), "Ana Ruiz")
        e = Enquiry.objects.get()
        self.assertEqual(self.client.get(reverse("admin:core_enquiry_change", args=[e.pk])).status_code, 200)
        for name in ("program", "institution", "faq", "costitem"):
            self.assertEqual(self.client.get(reverse(f"admin:core_{name}_changelist")).status_code, 200, name)


class IntakeTests(TestCase):
    def test_intakes_roll_over_each_year(self):
        text = "Feb 2027 | open\nJul\nSemester 1"
        self.assertEqual([i["label"] for i in parse_intakes(text, date(2026, 12, 10))], ["Feb 2027", "Jul 2027", "Semester 1"])
        later = parse_intakes(text, date(2027, 2, 1))
        self.assertEqual([i["label"] for i in later], ["Jul 2027", "Feb 2028", "Semester 1"])
        self.assertTrue(later[1]["open"])
        self.assertEqual([i["label"] for i in parse_intakes("Feb 2027\nFeb 2028", date(2027, 3, 1))], ["Feb 2028"])


@override_settings(STORAGES=STATIC)
class SeedTests(TestCase):
    def test_seed_and_remove(self):
        call_command("seed_bhutan", stdout=StringIO())
        rub = Institution.objects.get(short_name="RUB")
        self.assertEqual(rub.colleges.count(), 9)
        n = Program.objects.count()
        self.assertGreater(n, 30)
        call_command("seed_bhutan", stdout=StringIO())  # safe to run again
        self.assertEqual(Program.objects.count(), n)
        self.assertContains(self.client.get("/"), "Royal University of Bhutan")
        call_command("seed_bhutan", "--remove", stdout=StringIO())
        self.assertFalse(Institution.objects.exists())
