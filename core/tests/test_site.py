from datetime import date
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import CostItem, Enquiry, Institution, Offering, Program, parse_intakes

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
        # The website reads the ticks on the college pages (Offering), not programs.
        Offering.objects.create(institution=cls.cst, field="Engineering & IT", level="Bachelor")
        Offering.objects.create(institution=cls.rtc, field="Humanities & culture", level="Bachelor")
        cls.cst.intakes = "Jul 2099 | open"
        cls.cst.save()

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
        # It goes back to the form it came from after a few seconds (meta refresh; site.js counts down).
        self.assertContains(r, '<meta http-equiv="refresh" content="6;url=/programs/engineering-it/#enquire">', html=False)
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
        self.assertNotContains(r, "View college")  # no View college row: the whole card is the link
        self.assertContains(r, "What you can study at RUB")
        self.assertContains(r, 'href="#study"')  # the university page keeps its button
        self.assertContains(r, 'href="/programs/engineering-it/"')
        self.assertContains(r, 'class="smx-yes"')
        self.assertNotContains(r, self.civil.name)
        self.assertNotContains(r, "Interested in RUB?")  # the band is only on college pages

    def test_college_page_shows_study_areas(self):
        r = self.client.get(self.rtc.get_absolute_url())
        self.assertContains(r, "What you can study here")
        self.assertContains(r, "Enquire about studying here")  # "Interested in ...?" band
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
        for name in ("institution", "faq", "costitem"):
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


class LogoTests(TestCase):
    """College logos: uploaded on the admin college page, checked, shown in the round logo, served by our own address."""

    def setUp(self):
        import shutil
        import tempfile
        from django.contrib.auth.models import User
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, True)
        over = override_settings(MEDIA_ROOT=self.media, STORAGES=STATIC)
        over.enable(); self.addCleanup(over.disable)
        self.cst = Institution.objects.create(name="College of Science and Technology", short_name="CST", colour="#7A3FA0")
        Program.objects.create(institution=self.cst, name="Bachelor of Civil Engineering", level="Bachelor",
                               field="Engineering & IT")
        self.client.force_login(User.objects.create_superuser("boss", "boss@example.com", "a-long-password-1"))

    def png(self, name="logo.png", fmt="PNG", size=(64, 64)):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        buf = __import__("io").BytesIO()
        Image.new("RGB", size, (122, 30, 44)).save(buf, fmt)
        return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")

    def noisy_png(self):
        import os
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        buf = __import__("io").BytesIO()
        Image.frombytes("RGB", (1000, 1000), os.urandom(3_000_000)).save(buf, "PNG")
        return SimpleUploadedFile("big.png", buf.getvalue(), content_type="image/png")

    def post(self, **extra):
        data = {"name": self.cst.name, "short_name": "CST", "website_url": "", "description": "", "parent": "",
                "town": "", "district": "", "colour": "#7a3fa0", "show_on_website": "on", "sort_order": "100",
                "slug": "cst", "_save": "Save", **extra}
        return self.client.post(reverse("admin:core_institution_change", args=[self.cst.pk]), data)

    def test_card_page(self):
        r = self.client.get(reverse("admin:core_institution_change", args=[self.cst.pk]))
        for text in ("Institution", "Where it is", "Upload logo", "Choose picture", "What you can study here",
                     "Show on website", "Order in lists"):
            self.assertContains(r, text)
        self.assertNotContains(r, "Page address")  # filled in from the short name, not shown (decided)
        self.assertNotContains(r, "Add program")  # programs are not in the admin (decided)
        self.assertNotContains(r, "Bachelor of Civil Engineering")
        self.assertContains(r, 'enctype="multipart/form-data"')
        self.assertNotContains(r, "related-widget-wrapper-link")  # no edit/add icons beside "Part of"
        self.assertEqual(self.client.get(reverse("admin:core_institution_add")).status_code, 200)

    def test_upload_show_replace_remove(self):
        import os
        r = self.post(logo=self.png())
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["adminform"].form.errors)
        self.cst.refresh_from_db()
        self.assertTrue(self.cst.logo.name.startswith("logos/") and self.cst.logo.name.endswith(".png"))
        self.assertNotIn("logo", os.path.basename(self.cst.logo.name))  # saved under a random name
        self.assertEqual(self.cst.colour, "#7A3FA0")
        # On the website: the picture in the round logo, through our own address.
        page = self.client.get(self.cst.get_absolute_url())
        self.assertContains(page, '<span class="has-logo"><img src="%s"' % self.cst.logo_url, html=False)
        self.client.logout()
        r = self.client.get(self.cst.logo_url)
        self.assertEqual((r.status_code, r["X-Content-Type-Options"]), (200, "nosniff"))
        # A hidden college's logo isn't shown to visitors.
        Institution.objects.filter(pk=self.cst.pk).update(show_on_website=False)
        self.assertEqual(self.client.get(self.cst.logo_url).status_code, 404)
        Institution.objects.filter(pk=self.cst.pk).update(show_on_website=True)
        self.client.force_login(__import__("django.contrib.auth.models", fromlist=["User"]).User.objects.get(username="boss"))
        # Replacing removes the old file; removing clears it.
        first = os.path.join(self.media, self.cst.logo.name)
        self.assertEqual(self.post(logo=self.png("new.jpg", "JPEG")).status_code, 302)
        self.cst.refresh_from_db()
        self.assertTrue(self.cst.logo.name.endswith(".jpg"))
        self.assertFalse(os.path.exists(first))
        second = os.path.join(self.media, self.cst.logo.name)
        self.post(**{"logo-clear": "on"})
        self.cst.refresh_from_db()
        self.assertFalse(self.cst.logo)
        self.assertFalse(os.path.exists(second))
        self.assertContains(self.client.get(self.cst.get_absolute_url()), "<span>CST</span>", html=False)

    def test_bad_files_are_refused(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        for f, message in ((SimpleUploadedFile("logo.png", b"not a picture"), "damaged or not a picture"),
                           (SimpleUploadedFile("logo.svg", b"<svg onload='x()'/>"), "PNG, JPG or WebP"),
                           (self.png("logo.png", "JPEG"), "does not look like a real"),
                           (self.noisy_png(), "larger than 2 MB"),
                           (self.png("logo.webp", "PNG"), "does not look like a real")):
            self.assertContains(self.post(logo=f), message, msg_prefix=f.name)
        self.cst.refresh_from_db()
        self.assertFalse(self.cst.logo)


class ProgramsOutOfAdminTests(TestCase):
    """Programs are not in the admin at all (decided): no sidebar item, list, pages, dashboard cards or access row.
    A college with programs can still be deleted (they go with it), and old enquiries keep the program's name."""

    def setUp(self):
        from django.contrib.auth.models import User
        self.cst = Institution.objects.create(name="College of Science and Technology", short_name="CST")
        self.p = Program.objects.create(institution=self.cst, name="Bachelor of Architecture", level="Bachelor",
                                        field="Architecture")
        self.client.force_login(User.objects.create_superuser("boss", "boss@example.com", "a-long-password-1"))

    def test_no_program_pages(self):
        from django.urls import NoReverseMatch
        with self.assertRaises(NoReverseMatch):
            reverse("admin:core_program_changelist")
        self.assertEqual(self.client.get("/adm/core/program/").status_code, 404)
        r = self.client.get(reverse("admin:index"))
        self.assertNotContains(r, "/adm/core/program/")
        self.assertNotContains(r, "Programs on the website")
        self.assertContains(r, "Study areas on the website")
        from core.user_admin import AREAS
        self.assertNotIn("program", [a[0] for a in AREAS])

    def test_college_with_programs_can_be_deleted(self):
        r = self.client.post(reverse("admin:core_institution_delete", args=[self.cst.pk]), {"post": "yes"})
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Program.objects.exists())

    def test_migration_keeps_program_names_on_enquiries(self):
        from importlib import import_module
        from django.apps import apps
        e = Enquiry.objects.create(full_name="Old Student", email="old@example.com", program=self.p)
        import_module("core.migrations.0018_programs_out_of_admin").keep_program_names(apps, None)
        self.p.delete()
        e.refresh_from_db()
        self.assertEqual((e.program_id, e.program_name), (None, "Bachelor of Architecture"))


class UserAdminTests(TestCase):
    """Users page in SD Education's design: details, access cards, None/View/Edit areas, sign-in tiles."""

    def setUp(self):
        from django.contrib.auth.models import User
        self.boss = User.objects.create_superuser("boss", "boss@example.com", "a-long-password-1")
        self.kim = User.objects.create_user("kim", "kim@example.com", "a-long-password-2", is_staff=True,
                                            first_name="Kim")
        self.client.force_login(self.boss)

    def data(self, **extra):
        return {"full_name": "Kim Lee Ng", "email": "kim@example.com", "username": "kim", "role": "staff",
                "is_active": "on", "access_enquiry": "edit", "access_institution": "view", "access_program": "none",
                "access_faq": "none", "access_costitem": "none", "_save": "Save", **extra}

    def test_page_and_save(self):
        url = reverse("admin:auth_user_change", args=[self.kim.pk])
        r = self.client.get(url)
        for text in ("Their details", "What they can do", "No staff access", "Admin access", "Set all", "Sign-in",
                     "Set a new password", "Email a reset link", "Can sign in"):
            self.assertContains(r, text)
        self.assertEqual(self.client.post(url, self.data()).status_code, 302)
        self.kim.refresh_from_db()
        self.assertEqual((self.kim.first_name, self.kim.last_name, self.kim.is_staff), ("Kim", "Lee Ng", True))
        self.assertTrue(self.kim.has_perm("core.change_enquiry"))
        self.assertTrue(self.kim.has_perm("core.view_institution"))
        self.assertFalse(self.kim.has_perm("core.change_institution"))

    def test_no_lockout_and_no_delete(self):
        self.client.post(reverse("admin:auth_user_change", args=[self.boss.pk]),
                         self.data(full_name="Boss", email="boss@example.com", username="boss", role="none"))
        self.boss.refresh_from_db()
        self.assertTrue(self.boss.is_superuser and self.boss.is_active)  # own access can't be changed
        self.assertEqual(self.client.get(reverse("admin:auth_user_delete", args=[self.kim.pk])).status_code, 403)

    def test_add_and_reset_link(self):
        r = self.client.post(reverse("admin:auth_user_add"), {
            "full_name": "Pema Dorji", "email": "Pema@Example.com", "username": "", "role": "staff",
            "password1": "a-good-password-77", "password2": "a-good-password-77", "_save": "Add user"})
        from django.contrib.auth.models import User
        pema = User.objects.get(email="pema@example.com")
        self.assertRedirects(r, reverse("admin:auth_user_change", args=[pema.pk]))
        self.assertEqual((pema.username, pema.first_name, pema.is_staff), ("pema", "Pema", True))
        self.client.post(reverse("admin:auth_user_send_reset", args=[pema.pk]))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/account/reset/", mail.outbox[0].body)


class CollegeListTests(TestCase):
    """Colleges list: SD Education's tabs, filter bar, Add button top right, rows per page."""

    def setUp(self):
        from django.contrib.auth.models import User
        self.rub = Institution.objects.create(name="Royal University of Bhutan", short_name="RUB")
        Institution.objects.create(name="College of Science and Technology", short_name="CST", parent=self.rub)
        Institution.objects.create(name="Hidden College", short_name="HC", parent=self.rub, show_on_website=False)
        self.client.force_login(User.objects.create_superuser("boss", "boss@example.com", "a-long-password-1"))
        self.url = reverse("admin:core_institution_changelist")

    def test_bar(self):
        r = self.client.get(self.url)
        for text in ("Universities and colleges on the website", "Add college", "Part of:", "Not part of a university",
                     "Showing 3 of 3", "per page"):
            self.assertContains(r, text)
        self.assertContains(r, 'class="fb-tab fb-tab--warn"')
        self.assertNotContains(r, 'id="changelist-filter"')
        self.assertEqual(self.client.get(self.url + "?show_on_website__exact=0").context["cl"].result_count, 1)
        self.assertEqual(self.client.get(self.url + "?part_of=%d" % self.rub.pk).context["cl"].result_count, 2)
        self.assertEqual(self.client.get(self.url + "?part_of=none").context["cl"].result_count, 1)
        self.assertRedirects(self.client.get(self.url + "?per=20"), self.url)
        self.assertEqual(self.client.session["sd_per_page:core.institution"], 20)

    def test_every_list_has_the_bar(self):
        for name in ("core_enquiry", "core_institution", "core_faq", "core_costitem",
                     "core_authenticatordevice", "auth_user"):
            r = self.client.get(reverse(f"admin:{name}_changelist"))
            self.assertContains(r, 'class="fb-bar"', msg_prefix=name)
            self.assertNotContains(r, 'id="changelist-filter"', msg_prefix=name)
        # The dashboard's links still pick the right tab.
        base = reverse("admin:core_enquiry_changelist")
        self.assertContains(self.client.get(base + "?status__exact=new"), 'class="fb-tab is-on fb-tab--warn"')
        self.assertContains(self.client.get(base + "?assigned=me"), "Assigned to me <b>")


class InternationalStudentsTests(TestCase):
    def setUp(self):
        self.rub = Institution.objects.create(name="Royal University of Bhutan", short_name="RUB", slug="rub")
        self.college = Institution.objects.create(name="Gedu College of Business Studies", short_name="GCBS",
                                                  slug="gcbs", parent=self.rub)

    def test_own_page_links_to_rub_in_a_new_tab(self):
        r = self.client.get(reverse("core:international"))
        html = r.content.decode()
        self.assertIn('id="intl"', html)
        self.assertIn('href="https://www.rub.edu.bt/international-students/" target="_blank" rel="noopener"', html)
        self.assertIn("IELTS 5.5", html)
        home = self.client.get("/").content.decode()
        self.assertNotIn('id="intl"', home)  # its own page now, not a home page section (decided)
        self.assertIn('href="/international-students/"', home)  # top menu and footer

    def test_rub_page_has_the_link_and_colleges_do_not(self):
        self.assertContains(self.client.get("/colleges/rub/"), "www.rub.edu.bt/international-students/")
        self.assertNotContains(self.client.get("/colleges/gcbs/"), "www.rub.edu.bt/international-students/")

    def test_hidden_university_hides_the_page(self):
        Institution.objects.filter(pk=self.rub.pk).update(show_on_website=False)
        self.assertEqual(self.client.get(reverse("core:international")).status_code, 404)


class ClcsWebsiteMigrationTests(TestCase):
    def test_old_address_moves_and_others_stay(self):
        from importlib import import_module
        from django.apps import apps
        mig = import_module("core.migrations.0005_clcs_website")
        old = Institution.objects.create(name="College of Language and Culture Studies", short_name="CLCS", slug="clcs",
                                         website_url="https://www.clcs.edu.bt")
        other = Institution.objects.create(name="Other", short_name="OC", slug="oc", website_url="https://example.bt")
        mig.forwards(apps, None)
        old.refresh_from_db(); other.refresh_from_db()
        self.assertEqual(old.website_url, "https://www.tchs.edu.bt/academics")
        self.assertEqual(other.website_url, "https://example.bt")


class ThanksGoesBackTests(TestCase):
    def test_general_form_goes_back_to_apply(self):
        self.client.post("/apply/", {**PERSON, "residence": "AU", "phone": "0412 345 678"})
        self.assertContains(self.client.get(reverse("core:thanks")), 'content="6;url=/apply/"', html=False)


class EnquiryAdminTests(TestCase):
    """Admin enquiry page in cards: the student's details read only, Progress (Stage, Counsellor, Staff notes) saves."""

    def setUp(self):
        from django.contrib.auth.models import User
        self.boss = User.objects.create_superuser("boss", "boss@example.com", "a-long-password-1")
        self.client.force_login(self.boss)
        self.e = Enquiry.objects.create(full_name="Karma Wangmo", email="karma@example.com", phone="+9779812345678",
                                        residence="Nepal", citizenship="Nepal", field="Science", level="Bachelor",
                                        message="When is the next intake?")

    def test_page_shows_cards_and_saves_progress(self):
        url = reverse("admin:core_enquiry_change", args=[self.e.pk])
        r = self.client.get(url)
        for text in ("Contact details", "What they want to study", "Their message", "When is the next intake?",
                     'href="mailto:karma@example.com"', "Nobody yet"):
            self.assertContains(r, text)
        r = self.client.post(url, {"status": "contacted", "assigned_to": self.boss.pk, "staff_notes": "Called.",
                                   "full_name": "Changed", "email": self.e.email, "phone": self.e.phone,
                                   "_save": "Save"})
        self.assertEqual(r.status_code, 302)
        self.e.refresh_from_db()
        self.assertEqual((self.e.status, self.e.assigned_to, self.e.staff_notes, self.e.full_name),
                         ("contacted", self.boss, "Called.", "Karma Wangmo"))  # the student's details can't be changed


class CostItemAdminTests(TestCase):
    """Living cost page in cards (amounts in Nu.) with a preview of its row on the home page in each currency."""

    def setUp(self):
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.create_superuser("boss", "boss@example.com", "a-long-password-1"))
        self.c = CostItem.objects.create(item="Food", nu_from=10000, nu_to=17000, sort_order=10)

    def test_page_and_save(self):
        url = reverse("admin:core_costitem_change", args=[self.c.pk])
        r = self.client.get(url)
        for text in ("How it looks on the website", "Rough monthly costs", "data-cost-preview", "<span>Nu.</span>",
                     "Nu. and Indian rupees only"):
            self.assertContains(r, text)
        r = self.client.post(url, {"item": "Food and groceries", "nu_from": 11000, "nu_to": 18000, "sort_order": 5,
                                   "_save": "Save"})
        self.assertEqual(r.status_code, 302)
        self.c.refresh_from_db()
        self.assertEqual((self.c.item, self.c.nu_from, self.c.nu_to, self.c.sort_order), ("Food and groceries", 11000, 18000, 5))
        r = self.client.post(url, {"item": "Food", "nu_from": 5000, "nu_to": 4000, "sort_order": 5, "_save": "Save"})
        self.assertContains(r, "Make this the same as From or more.")
        self.assertEqual(self.client.get(reverse("admin:core_costitem_add")).status_code, 200)


class CurrencyTests(TestCase):
    """Living costs in the visitor's currency: rates from the rate service (a fake here), kept, and rounded."""

    ANSWER = {"result": "success", "base_code": "BTN", "time_last_update_unix": 1766448000,
              "rates": {"BTN": 1, "INR": 1, "USD": 0.01176, "AUD": 0.0178, "BDT": 1.43, "NPR": 1.6, "EUR": 0.011}}

    def fake(self, answer=None, fail=False):
        import io
        import json
        from unittest import mock
        calls = []

        def urlopen(req, timeout=None):
            calls.append(req.full_url)
            if fail:
                raise OSError("down")
            return io.BytesIO(json.dumps(answer or self.ANSWER).encode())
        return mock.patch("core.currency.urllib.request.urlopen", urlopen), calls

    def test_amounts_and_rounding(self):
        from core import currency
        rates = {**currency.PEGGED, "USD": 0.01176, "AUD": 0.0178, "BDT": 1.43}
        a = currency.amounts(5000, 10000, rates)
        self.assertEqual(a["BTN"], "5,000 to 10,000")
        self.assertEqual(a["INR"], "5,000 to 10,000")
        self.assertEqual(a["USD"], "60 to 120")      # 58.8 -> 60, 117.6 -> 120
        self.assertEqual(a["BDT"], "7,150 to 14,300")
        self.assertEqual(currency.amounts(850, None, rates)["USD"], "10")
        self.assertNotIn("NPR", a)                    # no rate, not offered

    def test_fetch_keep_and_fallback(self):
        from django.test import override_settings
        from core import currency
        from core.models import CostItem as C, CurrencyRates
        C.objects.create(item="Hostel room on campus", nu_from=5000, nu_to=10000)
        self.assertNotContains(self.client.get(reverse("core:home")), 'data-cur="USD"')  # no rates: Nu. and INR only
        patch, calls = self.fake()
        with override_settings(CURRENCY_RATES_URL="https://rates.example/BTN"), patch:
            r = self.client.get(reverse("core:home"))
            self.client.get(reverse("core:home"))
        self.assertEqual(len(calls), 1)               # fetched once, then kept
        for text in ('data-cur="USD"', "US$ 60 to 120", "Nu. 5,000 to 10,000", "Rates By Exchange Rate API"):
            self.assertContains(r, text)
        self.assertNotIn("EUR", CurrencyRates.objects.get().rates)
        CurrencyRates.objects.update(fetched_at=None, tried_at=None)
        patch, calls = self.fake(fail=True)
        with override_settings(CURRENCY_RATES_URL="https://rates.example/BTN"), patch:
            r = self.client.get(reverse("core:home"))
        self.assertEqual(len(calls), 1)
        self.assertContains(r, "US$ 60 to 120")       # the service is down: the last rates are kept
        patch, calls = self.fake(answer={"result": "error"})
        with override_settings(CURRENCY_RATES_URL="https://rates.example/BTN"), patch:
            currency.refresh(force=True)
        self.assertIn("USD", CurrencyRates.objects.get().rates)


class ReportsTests(TestCase):
    """Reports page: administrators only, CSV / PDF / Word, every download recorded, CSV formulas made safe."""

    def setUp(self):
        from django.contrib.auth.models import User
        self.boss = User.objects.create_superuser("boss", "boss@example.com", "a-long-password-1")
        self.staff = User.objects.create_user("sam", "sam@example.com", "a-long-password-2", is_staff=True)
        Enquiry.objects.create(full_name="=HYPERLINK(1)", email="a@example.com", phone="+9779812345678",
                               citizenship="Nepal", field="Science", level="Bachelor", assigned_to=self.boss)
        Enquiry.objects.create(full_name="Pema Choden", email="p@example.com", phone="+919876543210",
                               citizenship="India", status=Enquiry.ENROLLED)

    def test_staff_cannot_open_reports(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse("admin:reports")).status_code, 403)

    def test_page_and_downloads(self):
        from core.models import ReportDownload
        self.client.force_login(self.boss)
        r = self.client.get(reverse("admin:reports"))
        for text in ("Choose a report", "Counsellor progress", "Download report"):
            self.assertContains(r, text)
        self.assertNotContains(r, 'value="areas"')  # Study areas report removed (decided)
        self.assertNotContains(self.client.get(reverse("admin:index")), "Download reports")  # removed from the dashboard
        r = self.client.get(reverse("admin:reports"), {"report": "enquiries", "fmt": "csv"})
        body = r.content.decode("utf-8-sig")
        self.assertIn("attachment;", r["Content-Disposition"])
        self.assertIn("'=HYPERLINK(1)", body)       # formula made safe
        self.assertIn("+9779812345678", body)       # phone numbers stay as they are
        for rep in ("enquiries", "progress"):
            for fmt, start in (("pdf", b"%PDF"), ("docx", b"PK")):
                r = self.client.get(reverse("admin:reports"), {"report": rep, "fmt": fmt})
                self.assertTrue(r.content.startswith(start), (rep, fmt))
        self.assertEqual(ReportDownload.objects.count(), 5)
        d = ReportDownload.objects.order_by("created_at").first()
        self.assertEqual((d.username, d.report, d.file_type, d.rows, d.period), ("boss", "enquiries", "csv", 2, "All dates"))
        self.assertEqual(self.client.get(reverse("admin:core_reportdownload_changelist")).status_code, 200)

    def test_dates_checked(self):
        self.client.force_login(self.boss)
        r = self.client.get(reverse("admin:reports"), {"report": "progress", "fmt": "csv",
                                                       "date_from": "2026-12-10", "date_to": "2026-12-01"})
        self.assertContains(r, "The end date must be on or after the start date.")


class ContactDetailsTests(TestCase):
    def test_footer_shows_office_details(self):
        from core import content
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, f'href="mailto:{content.CONTACT["email"]}"')
        self.assertContains(r, f'href="tel:{content.CONTACT["phone_tel"]}"')
        self.assertContains(r, content.CONTACT["address"])
        self.assertEqual(content._tel(content.DEFAULT_PHONE), "+97577106892")


class SocialLinksTests(TestCase):
    """Footer social media icons: only those set in .env, https addresses only, WhatsApp from a number."""

    def test_links_from_env_and_footer(self):
        import os
        from unittest import mock

        from core import content, context_processors
        env = {"SOCIAL_FACEBOOK": "https://www.facebook.com/example", "SOCIAL_INSTAGRAM": "http://not-https.example",
               "SOCIAL_TIKTOK": "", "SOCIAL_YOUTUBE": "javascript:alert(1)", "SOCIAL_WHATSAPP": "+975 77106892"}
        with mock.patch.dict(os.environ, env):
            links = content._social()
        self.assertEqual([s["key"] for s in links], ["facebook", "whatsapp"])
        self.assertEqual(links[1]["url"], "https://wa.me/97577106892")
        with mock.patch.object(context_processors, "SOCIAL", links):
            r = self.client.get(reverse("core:home"))
        self.assertContains(r, 'href="https://www.facebook.com/example" target="_blank" rel="noopener noreferrer"')
        self.assertContains(r, "Follow us")
        with mock.patch.object(context_processors, "SOCIAL", []):
            self.assertNotContains(self.client.get(reverse("core:home")), "Follow us")


class PhdLevelTests(TestCase):
    """PhD is a study level: once a college has a PhD program on the website it shows like the other levels."""

    def test_phd_program_shows(self):
        cnr = Institution.objects.create(name="College of Natural Resources", short_name="CNR", town="Lobesa")
        Program.objects.create(institution=cnr, name="Doctor of Philosophy in Climate Studies", level="PhD",
                               field="Environment & agriculture")
        Offering.objects.create(institution=cnr, field="Environment & agriculture", level="PhD")
        r = self.client.get(cnr.get_absolute_url())
        self.assertContains(r, "PhD")
        self.assertNotContains(r, "Doctor of Philosophy")  # program names are never shown
        self.assertContains(self.client.get(reverse("core:apply")), '<option value="PhD">PhD</option>', html=False)
        self.assertContains(self.client.get(reverse("core:area", args=["environment-agriculture"])), "PhD")


class HomeVideoTests(TestCase):
    """Home page video from Facebook: our cover and play button only, Facebook's player loaded after play (site.js)."""

    def setUp(self):
        from core.models import HomeVideo
        self.v = HomeVideo.objects.get()  # made by migration 0008

    def test_hidden_until_switched_on(self):
        r = self.client.get("/")
        self.assertNotContains(r, "data-fbvideo")
        self.assertEqual(self.client.get(reverse("core:home_video_cover")).status_code, 404)

    def test_shown_with_cover_and_link(self):
        self.v.facebook_url = "https://www.facebook.com/studyinbhutan/videos/1234567890"
        self.v.title, self.v.show_on_website = "Campus and culture", True
        self.v.save()
        r = self.client.get("/")
        self.assertContains(r, 'href="https://www.facebook.com/studyinbhutan/videos/1234567890"')
        self.assertContains(r, 'data-fbvideo="https://www.facebook.com/plugins/video.php?href=https%3A%2F%2Fwww.facebook.com%2Fstudyinbhutan%2Fvideos%2F1234567890')
        self.assertContains(r, "Campus and culture")
        self.assertNotContains(r, "<iframe")  # nothing from Facebook until play is pressed
        self.assertIn("frame-src https://www.facebook.com", r["Content-Security-Policy"])
        self.assertIn("data-vpanel", r.content.decode())  # our pause panel covers Facebook's suggestions

    def test_link_checks(self):
        from django.core.exceptions import ValidationError
        from core.models import clean_facebook_video_url
        self.assertEqual(clean_facebook_video_url("https://m.facebook.com/watch/?v=123&ref=sharing"),
                         "https://www.facebook.com/watch/?v=123")
        self.assertEqual(clean_facebook_video_url("https://fb.watch/abc123/"), "https://fb.watch/abc123/")
        for bad in ("http://www.facebook.com/x/videos/1", "https://www.facebook.com/studyinbhutan",
                    "https://evil.example.com/videos/1", "javascript:alert(1)"):
            with self.assertRaises(ValueError):
                clean_facebook_video_url(bad)
        self.v.show_on_website = True
        with self.assertRaises(ValidationError):
            self.v.full_clean()  # no link yet

    def test_admin_page(self):
        from django.contrib.auth.models import User
        User.objects.create_superuser("boss", "boss@example.com", "a-long-password-123")
        self.client.login(username="boss", password="a-long-password-123")
        r = self.client.get(reverse("admin:core_homevideo_changelist"))
        self.assertRedirects(r, reverse("admin:core_homevideo_change", args=[self.v.pk]))
        r = self.client.get(reverse("admin:core_homevideo_change", args=[self.v.pk]))
        self.assertContains(r, "Facebook video link")
        self.assertContains(r, "data-cover-editor")
        r = self.client.post(reverse("admin:core_homevideo_change", args=[self.v.pk]), {
            "source": "facebook",
            "facebook_url": "https://www.facebook.com/studyinbhutan", "title": "T",
            "show_on_website": "on"})
        self.assertContains(r, "This is not a video link")
        r = self.client.post(reverse("admin:core_homevideo_change", args=[self.v.pk]), {
            "source": "facebook",
            "facebook_url": "https://web.facebook.com/studyinbhutan/videos/987/", "title": "T",
            "show_on_website": "on"})
        self.assertEqual(r.status_code, 302)
        self.v.refresh_from_db()
        self.assertEqual(self.v.facebook_url, "https://www.facebook.com/studyinbhutan/videos/987/")


class HomeVideoYouTubeTests(TestCase):
    """Home page video from YouTube (December 2026): our cover until play, then YouTube's privacy-enhanced player;
    plus the optional "Video courtesy" line for any source."""

    def setUp(self):
        from core.models import HomeVideo
        self.v = HomeVideo.objects.get()

    def test_link_checks(self):
        from core.models import clean_youtube_url
        want = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        for ok in ("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=30s", "https://youtu.be/dQw4w9WgXcQ?si=abc",
                   "https://m.youtube.com/watch?v=dQw4w9WgXcQ", "https://www.youtube.com/shorts/dQw4w9WgXcQ",
                   "https://www.youtube.com/live/dQw4w9WgXcQ", "https://www.youtube.com/embed/dQw4w9WgXcQ"):
            self.assertEqual(clean_youtube_url(ok), want)
        for bad in ("https://www.youtube.com/@studyinbhutan", "https://www.youtube.com/watch?v=short",
                    "https://evil.example.com/watch?v=dQw4w9WgXcQ", "javascript:alert(1)"):
            with self.assertRaises(ValueError):
                clean_youtube_url(bad)

    def test_shown_with_cover_link_and_courtesy(self):
        self.v.source, self.v.youtube_url = "youtube", "https://youtu.be/dQw4w9WgXcQ"
        self.v.courtesy, self.v.show_on_website = "Samtse College of Education", True
        self.v.full_clean(); self.v.save()
        r = self.client.get("/")
        self.assertContains(r, 'href="https://www.youtube.com/watch?v=dQw4w9WgXcQ"')
        self.assertContains(r, 'data-ytvideo="https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?autoplay=1&amp;rel=0&amp;playsinline=1"')
        self.assertContains(r, "Video courtesy: Samtse College of Education")
        self.assertContains(r, "Plays from YouTube")
        self.assertNotContains(r, "data-fbvideo")
        self.assertNotContains(r, "<iframe")  # nothing from YouTube until play is pressed
        self.assertIn("https://www.youtube-nocookie.com", r["Content-Security-Policy"])

    def test_courtesy_with_facebook_and_none_when_empty(self):
        self.v.facebook_url = "https://www.facebook.com/studyinbhutan/videos/1234567890"
        self.v.show_on_website = True
        self.v.save()
        self.assertNotContains(self.client.get("/"), "Video courtesy")
        self.v.courtesy = "Royal University of Bhutan"
        self.v.save()
        self.assertContains(self.client.get("/"), "Video courtesy: Royal University of Bhutan")

    def test_channel_link(self):
        from django.core.exceptions import ValidationError
        from core.models import clean_youtube_channel_url
        self.assertEqual(clean_youtube_channel_url("https://m.youtube.com/@SamtseCE/videos"), "https://www.youtube.com/@SamtseCE")
        self.assertEqual(clean_youtube_channel_url("https://youtube.com/channel/UC123abc"), "https://www.youtube.com/channel/UC123abc")
        for bad in ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "https://evil.example.com/@x", "javascript:alert(1)"):
            with self.assertRaises(ValueError):
                clean_youtube_channel_url(bad)
        self.v.channel_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        with self.assertRaises(ValidationError):
            self.v.full_clean()
        self.v.facebook_url = "https://www.facebook.com/studyinbhutan/videos/1234567890"
        self.v.channel_url, self.v.show_on_website = "https://www.youtube.com/@SamtseCE", True
        self.v.save()
        r = self.client.get("/")
        self.assertContains(r, 'class="whyvid-chan" href="https://www.youtube.com/@SamtseCE"')
        self.assertNotContains(r, "Video courtesy:")

    def test_admin_saves_youtube(self):
        from django.contrib.auth.models import User
        User.objects.create_superuser("boss", "boss@example.com", "a-long-password-123")
        self.client.login(username="boss", password="a-long-password-123")
        url = reverse("admin:core_homevideo_change", args=[self.v.pk])
        self.assertContains(self.client.get(url), "YouTube video link")
        r = self.client.post(url, {"source": "youtube", "youtube_url": "https://www.youtube.com/@x", "title": "T", "show_on_website": "on"})
        self.assertContains(r, "This is not a video link")
        r = self.client.post(url, {"source": "youtube", "youtube_url": "https://youtu.be/dQw4w9WgXcQ", "title": "T",
                                   "courtesy": "CST", "show_on_website": "on"})
        self.assertEqual(r.status_code, 302)
        self.v.refresh_from_db()
        self.assertEqual((self.v.source, self.v.youtube_url, self.v.courtesy), ("youtube", "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "CST"))


class HomeVideoUploadTests(TestCase):
    """The other source (both kept): an uploaded MP4/WebM in our own player, sent in parts (Range)."""

    def setUp(self):
        import tempfile
        from core.models import HomeVideo
        self.tmp = tempfile.mkdtemp()
        self.media = override_settings(MEDIA_ROOT=self.tmp, VIDEO_X_ACCEL=False)
        self.media.enable()
        self.v = HomeVideo.objects.get()

    def tearDown(self):
        import shutil
        self.media.disable()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_size_limit_is_1_gb(self):
        from django.core.exceptions import ValidationError
        from core.models import VIDEO_MAX_BYTES, validate_video
        self.assertEqual(VIDEO_MAX_BYTES, 1024 ** 3)
        f = self.mp4()
        f.size = 900 * 1024 ** 2  # 900 MB: allowed
        validate_video(f)
        f.size = 1024 ** 3 + 1
        with self.assertRaisesMessage(ValidationError, "larger than 1 GB"):
            validate_video(f)

    def mp4(self, body=None):
        from django.core.files.uploadedfile import SimpleUploadedFile
        return SimpleUploadedFile("clip.mp4", body or (b"\x00\x00\x00\x18ftypmp42" + b"x" * 1000), content_type="video/mp4")

    def admin_post(self, **extra):
        from django.contrib.auth.models import User
        User.objects.get_or_create(username="boss", defaults={"is_staff": True, "is_superuser": True})
        self.client.force_login(User.objects.get(username="boss"))
        data = {"source": "upload", "title": "T", "show_on_website": "on"}
        data.update(extra)
        return self.client.post(reverse("admin:core_homevideo_change", args=[self.v.pk]), data)

    def test_upload_play_and_ranges(self):
        self.assertContains(self.admin_post(), "Upload the video before showing it")
        self.assertEqual(self.admin_post(video_file=self.mp4(b"not a video at all")).status_code, 200)  # refused
        self.assertEqual(self.admin_post(video_file=self.mp4()).status_code, 302)
        self.v.refresh_from_db()
        self.assertTrue(self.v.video_file.name.startswith("videos/"))
        self.client.logout()
        r = self.client.get("/")
        self.assertContains(r, "data-vplayer")
        self.assertNotContains(r, "data-fbvideo")
        self.assertNotContains(r, "Plays from Facebook")
        url = self.v.video_url
        full = b"".join(self.client.get(url).streaming_content)
        self.assertEqual(len(full), 1012)
        r = self.client.get(url, HTTP_RANGE="bytes=4-11")
        self.assertEqual((r.status_code, r["Content-Range"]), (206, "bytes 4-11/1012"))
        self.assertEqual(b"".join(r.streaming_content), b"ftypmp42")
        self.assertEqual(self.client.get(url, HTTP_RANGE="bytes=5000-").status_code, 416)
        with override_settings(VIDEO_X_ACCEL=True):  # the live site: Nginx sends the file
            self.assertEqual(self.client.get(url)["X-Accel-Redirect"], "/protected-media/" + self.v.video_file.name)
        self.v.show_on_website = False
        self.v.save()
        self.assertEqual(self.client.get(url).status_code, 404)


class CounsellorDashboardTests(TestCase):
    """Counsellors (staff with enquiry access only) get their own dashboard: no program or college cards."""

    def setUp(self):
        from django.contrib.auth.models import Permission, User
        self.c = User.objects.create_user("coun", "coun@example.com", "a-long-password-123", is_staff=True,
                                          first_name="Pema")
        self.c.user_permissions.set(Permission.objects.filter(codename__in=["view_enquiry", "change_enquiry"]))
        base = dict(email="s@example.com", phone="+61412345678", citizenship="India", field="Science", level="Diploma")
        Enquiry.objects.create(full_name="Mine Student", assigned_to=self.c, status=Enquiry.CONTACTED, **base)
        Enquiry.objects.create(full_name="Waiting Student", **base)
        Enquiry.objects.create(full_name="Done Student", assigned_to=self.c, status=Enquiry.ENROLLED, **base)

    def test_counsellor_sees_own_work(self):
        self.client.login(username="coun", password="a-long-password-123")
        r = self.client.get(reverse("admin:index"))
        self.assertContains(r, "My students")
        self.assertContains(r, "Waiting for a counsellor")
        self.assertContains(r, "Mine Student")
        self.assertContains(r, "Waiting Student")
        self.assertNotContains(r, "Study areas on the website")
        self.assertNotContains(r, "Colleges</span>")
        self.assertEqual(r.context["stages"][-2]["n"], 1)  # one enrolled

    def test_admin_keeps_site_overview(self):
        from django.contrib.auth.models import User
        User.objects.create_superuser("boss", "boss@example.com", "a-long-password-123")
        self.client.login(username="boss", password="a-long-password-123")
        r = self.client.get(reverse("admin:index"))
        self.assertContains(r, "Study areas on the website")
        self.assertNotContains(r, "My students")


class StageTakesOnTests(TestCase):
    """A counsellor who changes the stage of an unassigned enquiry takes it on; administrators don't."""

    def setUp(self):
        from django.contrib.auth.models import Permission, User
        self.c = User.objects.create_user("coun2", "c2@example.com", "a-long-password-123", is_staff=True)
        self.c.user_permissions.set(Permission.objects.filter(codename__in=["view_enquiry", "change_enquiry"]))
        self.other = User.objects.create_user("other", "o@example.com", "a-long-password-123", is_staff=True)
        User.objects.create_superuser("boss2", "b2@example.com", "a-long-password-123")
        self.e = Enquiry.objects.create(full_name="Una Student", email="u@example.com", phone="+61412345678",
                                        citizenship="India")

    def post(self, user, **data):
        self.client.login(username=user, password="a-long-password-123")
        body = {"status": "new", "assigned_to": "", "staff_notes": "", "email": self.e.email, "phone": self.e.phone}
        body.update(data)
        return self.client.post(reverse("admin:core_enquiry_change", args=[self.e.pk]), body)

    def test_only_administrators_correct_email_and_phone(self):
        url = reverse("admin:core_enquiry_change", args=[self.e.pk])
        self.post("coun2", status="new", email="wrong@example.com", phone="+61400000000")  # ignored for counsellors
        self.e.refresh_from_db()
        self.assertEqual((self.e.email, self.e.phone), ("u@example.com", "+61412345678"))
        self.assertNotContains(self.client.get(url), 'name="email"')
        self.post("boss2", email=" Una.S@Example.com ", phone="+975 17 123 456")
        self.e.refresh_from_db()
        self.assertEqual((self.e.email, self.e.phone), ("una.s@example.com", "+97517123456"))
        self.assertTrue(self.e.events.filter(kind="contact", text__contains="u@example.com").exists())
        r = self.post("boss2", email="not-an-email", phone="12345")
        self.assertEqual(r.status_code, 200)  # shown again with the errors
        self.assertContains(r, "Enter a valid email address, for example name@gmail.com.")
        self.e.refresh_from_db()
        self.assertEqual(self.e.email, "una.s@example.com")
        # One pencil beside the name opens both boxes; they start closed, except after an error (opened to fix it).
        self.client.login(username="boss2", password="a-long-password-123")
        page = self.client.get(url).content.decode()
        self.assertEqual(page.count("data-contact-edit"), 1)
        self.assertEqual(page.count('class="eq-ed-box"'), 2)
        self.assertIn('<section class="ia-card" id="eq-contact">', page)
        self.assertIn('<section class="ia-card is-editing" id="eq-contact">', r.content.decode())
        self.client.login(username="coun2", password="a-long-password-123")
        self.assertNotContains(self.client.get(url), "data-contact-edit")

    def test_counsellor_takes_on(self):
        self.post("coun2", status="contacted")
        self.e.refresh_from_db()
        self.assertEqual(self.e.assigned_to, self.c)

    def test_counsellors_start_on_nobody_yet_with_three_tabs(self):
        url = reverse("admin:core_enquiry_changelist")
        self.client.login(username="coun2", password="a-long-password-123")
        r = self.client.get(url)
        self.assertRedirects(r, url + "?assigned=none")
        tabs = [t["label"] for t in self.client.get(url + "?assigned=none").context["fb_tabs"]]
        self.assertEqual(tabs, ["Nobody yet", "Assigned to me", "Offered to me"])
        self.assertEqual(self.client.get(url + "?status__exact=new").status_code, 200)  # the Stage filter still works
        self.client.login(username="boss2", password="a-long-password-123")
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)  # administrators keep All
        self.assertEqual(r.context["fb_tabs"][0]["label"], "All")

    def test_admin_does_not_take_on(self):
        self.post("boss2", status="contacted")
        self.e.refresh_from_db()
        self.assertIsNone(self.e.assigned_to)

    def test_existing_counsellor_kept(self):
        self.e.assigned_to = self.other
        self.e.save()
        self.post("coun2", status="applied", assigned_to=str(self.other.pk))
        self.e.refresh_from_db()
        self.assertEqual(self.e.assigned_to, self.other)

    def test_notes_only_does_not_take_on(self):
        self.post("coun2", staff_notes="Called, no answer")
        self.e.refresh_from_db()
        self.assertIsNone(self.e.assigned_to)


class HandoverTests(TestCase):
    """A counsellor offers their enquiry to another counsellor, who accepts or declines; history is kept."""

    def setUp(self):
        from django.contrib.auth.models import Permission, User
        perms = Permission.objects.filter(codename__in=["view_enquiry", "change_enquiry"])
        self.a = User.objects.create_user("pema", "pema@example.com", "a-long-password-123", is_staff=True, first_name="Pema")
        self.b = User.objects.create_user("sonam", "sonam@example.com", "a-long-password-123", is_staff=True, first_name="Sonam")
        self.x = User.objects.create_user("tashi", "tashi@example.com", "a-long-password-123", is_staff=True, first_name="Tashi")
        for u in (self.a, self.b, self.x):
            u.user_permissions.set(perms)
        self.e = Enquiry.objects.create(full_name="Una Student", email="u@example.com", phone="+61412345678",
                                        citizenship="India", assigned_to=self.a)
        self.url = reverse("admin:core_enquiry_handover", args=[self.e.pk])

    def as_(self, user):
        self.client.force_login(user)

    def test_offer_accept(self):
        self.as_(self.a)
        r = self.client.get(reverse("admin:core_enquiry_change", args=[self.e.pk]))
        self.assertContains(r, "Offer hand-over")
        self.assertNotContains(r, 'name="assigned_to"')  # counsellors don't pick the counsellor directly
        self.client.post(self.url, {"action": "offer", "ho_to": self.b.pk, "ho_note": "Going on leave"})
        self.e.refresh_from_db()
        self.assertEqual((self.e.assigned_to, self.e.handover_to), (self.a, self.b))  # still Pema's until accepted
        self.assertEqual(len(mail.outbox), 1)
        self.as_(self.b)
        self.assertContains(self.client.get(reverse("admin:core_enquiry_change", args=[self.e.pk])), "would like you to look after")
        self.assertContains(self.client.get(reverse("admin:index")), "Offered to you")
        self.client.post(self.url, {"action": "accept"})
        self.e.refresh_from_db()
        self.assertEqual((self.e.assigned_to, self.e.handover_to), (self.b, None))
        texts = list(self.e.events.values_list("text", flat=True))
        self.assertTrue(any("accepted the hand-over from Pema" in t for t in texts))
        self.assertTrue(any("offered this enquiry to Sonam: Going on leave" in t for t in texts))

    def test_decline_and_withdraw(self):
        self.as_(self.a)
        self.client.post(self.url, {"action": "offer", "ho_to": self.b.pk})
        self.as_(self.b)
        self.client.post(self.url, {"action": "decline"})
        self.e.refresh_from_db()
        self.assertEqual((self.e.assigned_to, self.e.handover_to), (self.a, None))
        self.as_(self.a)
        self.client.post(self.url, {"action": "offer", "ho_to": self.b.pk})
        self.client.post(self.url, {"action": "withdraw"})
        self.e.refresh_from_db()
        self.assertIsNone(self.e.handover_to)

    def test_others_cannot_hand_over_or_accept(self):
        self.as_(self.x)
        self.assertEqual(self.client.post(self.url, {"action": "offer", "ho_to": self.b.pk}).status_code, 404)  # not theirs: hidden
        self.as_(self.a)
        self.client.post(self.url, {"action": "offer", "ho_to": self.b.pk})
        self.as_(self.x)
        self.client.post(self.url, {"action": "accept"})  # not offered to Tashi
        self.e.refresh_from_db()
        self.assertEqual(self.e.assigned_to, self.a)

    def test_take_on_unassigned(self):
        self.e.assigned_to = None
        self.e.save()
        self.as_(self.x)
        self.assertContains(self.client.get(reverse("admin:core_enquiry_change", args=[self.e.pk])), "Take on this enquiry")
        self.client.post(self.url, {"action": "take"})
        self.e.refresh_from_db()
        self.assertEqual(self.e.assigned_to, self.x)
        self.as_(self.b)
        self.client.post(self.url, {"action": "take"})  # already taken
        self.e.refresh_from_db()
        self.assertEqual(self.e.assigned_to, self.x)

    def test_admin_chooses_directly(self):
        from django.contrib.auth.models import User
        boss = User.objects.create_superuser("boss3", "b3@example.com", "a-long-password-123")
        self.a.is_active = False  # only when its counsellor is switched off (decided)
        self.a.save()
        self.as_(boss)
        r = self.client.get(reverse("admin:core_enquiry_change", args=[self.e.pk]))
        self.assertContains(r, 'name="assigned_to"')
        self.client.post(reverse("admin:core_enquiry_change", args=[self.e.pk]),
                         {"status": "new", "assigned_to": self.b.pk, "staff_notes": "", "email": self.e.email,
                          "phone": self.e.phone})
        self.e.refresh_from_db()
        self.assertEqual(self.e.assigned_to, self.b)
        self.assertTrue(self.e.events.filter(text__contains="Counsellor changed to Sonam").exists())


class CollegeActionTests(TestCase):
    def test_no_action_row(self):
        from django.contrib.auth.models import User
        Institution.objects.create(name="Royal Thimphu College", short_name="RTC")
        self.client.force_login(User.objects.create_superuser("colb", "cb@example.com", "a-long-password-123"))
        r = self.client.get(reverse("admin:core_institution_changelist"))
        self.assertContains(r, "Royal Thimphu College")
        self.assertNotContains(r, "action-checkbox")
        self.assertNotContains(r, "delete_selected")


class EnquiryDeleteTests(TestCase):
    """Nobody deletes enquiries in the admin: not counsellors with every enquiry permission, not administrators."""

    def test_no_delete_action_and_no_status_column_on_all(self):
        from django.contrib.auth.models import User
        boss = User.objects.create_superuser("delb", "db@example.com", "a-long-password-123")
        e = Enquiry.objects.create(full_name="Una Student", email="u@example.com", phone="+61412345678", citizenship="India")
        self.client.force_login(boss)
        url = reverse("admin:core_enquiry_changelist")
        r = self.client.get(url)
        self.assertNotContains(r, "delete_selected")
        self.assertNotContains(r, "action-checkbox")  # no Action bar while Airtable is off
        self.assertNotContains(r, "column-status")  # All tab: no Status column
        self.assertContains(self.client.get(url + "?status__exact=new"), "column-status")  # other tabs keep it
        self.client.post(url, {"action": "delete_selected", "_selected_action": [e.pk], "post": "yes"})
        self.assertTrue(Enquiry.objects.filter(pk=e.pk).exists())  # sent by hand, still refused
        self.assertNotContains(self.client.get(reverse("admin:core_enquiry_change", args=[e.pk])), "Delete enquiry")
        self.assertEqual(self.client.get(reverse("admin:core_enquiry_delete", args=[e.pk])).status_code, 403)
        self.client.post(reverse("admin:core_enquiry_delete", args=[e.pk]), {"post": "yes"})
        self.assertTrue(Enquiry.objects.filter(pk=e.pk).exists())  # administrators can't delete one either

    def test_counsellor_cannot_delete(self):
        from django.contrib.auth.models import Permission, User
        c = User.objects.create_user("delc", "d@example.com", "a-long-password-123", is_staff=True)
        c.user_permissions.set(Permission.objects.filter(codename__endswith="_enquiry"))
        e = Enquiry.objects.create(full_name="Una Student", email="u@example.com", phone="+61412345678", citizenship="India")
        self.client.force_login(c)
        r = self.client.get(reverse("admin:core_enquiry_change", args=[e.pk]))
        self.assertContains(r, "All enquiries")
        self.assertNotContains(r, "Delete enquiry")
        self.assertEqual(self.client.get(reverse("admin:core_enquiry_delete", args=[e.pk])).status_code, 403)
        self.assertNotContains(self.client.get(reverse("admin:core_enquiry_changelist"), follow=True), "delete_selected")
        self.assertNotContains(self.client.get(reverse("admin:core_enquiry_changelist"), follow=True), "action-checkbox")  # no Action bar or tick boxes


class DocumentTests(TestCase):
    """Student documents on the admin enquiry page: checked uploads, private downloads, only administrators delete."""

    def setUp(self):
        import tempfile
        from django.contrib.auth.models import Permission, User
        self.tmp = tempfile.mkdtemp()
        self.media = override_settings(MEDIA_ROOT=self.tmp)
        self.media.enable()
        self.c = User.objects.create_user("docc", "dc@example.com", "a-long-password-123", is_staff=True, first_name="Pema")
        self.c.user_permissions.set(Permission.objects.filter(codename__in=["view_enquiry", "change_enquiry"]))
        self.e = Enquiry.objects.create(full_name="Una Student", email="u@example.com", phone="+61412345678", citizenship="India")
        self.up = reverse("admin:core_enquiry_documents", args=[self.e.pk])

    def tearDown(self):
        import shutil
        self.media.disable()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def pdf(self, name="passport.pdf", body=b"%PDF-1.4\n%test\n"):
        from django.core.files.uploadedfile import SimpleUploadedFile
        return SimpleUploadedFile(name, body, content_type="application/pdf")

    def test_upload_download_delete(self):
        import os
        from core.models import Document
        self.client.force_login(self.c)
        self.client.post(self.up, {"upload": "1", "doc_kind": "passport", "doc_file": self.pdf()})
        doc = Document.objects.get()
        self.assertEqual((doc.original_name, doc.kind, doc.uploaded_by), ("passport.pdf", "passport", self.c))
        self.assertTrue(doc.file.name.startswith("documents/") and "passport" not in doc.file.name)  # random name
        r = self.client.get(reverse("admin:core_enquiry_change", args=[self.e.pk]))
        self.assertContains(r, "passport.pdf")
        self.assertNotContains(r, 'name="delete"')  # counsellors don't delete
        r = self.client.get(reverse("admin:core_enquiry_document", args=[self.e.pk, doc.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r["Content-Disposition"])
        self.assertIn("no-store", r["Cache-Control"])
        self.assertEqual(self.client.post(self.up, {"delete": doc.pk}).status_code, 403)
        self.assertTrue(self.e.events.filter(text__contains="Document uploaded: passport.pdf").exists())
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.create_superuser("bossdoc", "bdoc@example.com", "a-long-password-123"))
        path = doc.file.path
        self.client.post(self.up, {"delete": doc.pk})
        self.assertFalse(Document.objects.exists())
        self.assertFalse(os.path.exists(path))  # the file is removed too

    def test_fake_or_large_files_refused(self):
        from core.models import Document
        self.client.force_login(self.c)
        r = self.client.post(self.up, {"upload": "1", "doc_file": self.pdf(body=b"MZ not a pdf")}, follow=True)
        self.assertContains(r, "does not look like a real PDF")
        self.client.post(self.up, {"upload": "1", "doc_file": self.pdf("run.exe")})
        self.client.post(self.up, {"upload": "1", "doc_file": self.pdf(body=b"%PDF-" + b"0" * (10 * 1024 * 1024 + 1))})
        self.assertFalse(Document.objects.exists())

    def test_others_cannot_download(self):
        from django.contrib.auth.models import User
        from core.models import Document
        self.client.force_login(self.c)
        self.client.post(self.up, {"upload": "1", "doc_file": self.pdf()})
        doc = Document.objects.get()
        self.client.logout()
        url = reverse("admin:core_enquiry_document", args=[self.e.pk, doc.pk])
        self.assertEqual(self.client.get(url).status_code, 302)  # to the sign-in page
        self.client.force_login(User.objects.create_user("nostaff", "n@example.com", "a-long-password-123", is_staff=True))
        self.assertEqual(self.client.get(url).status_code, 403)


class PasswordReuseTests(TestCase):
    """A new password can't be the current one or one of the 4 before it (any page that sets a password)."""

    def test_used_passwords_refused(self):
        from django.contrib.auth.models import User
        u = User.objects.create_user("reuse", "r@example.com", "first-long-password-1", is_staff=True)
        self.client.force_login(u)
        url = reverse("admin:password_change")

        def change(old, new):
            return self.client.post(url, {"old_password": old, "new_password1": new, "new_password2": new})

        r = change("first-long-password-1", "first-long-password-1")
        self.assertContains(r, "You have used this password before")
        pwds = ["first-long-password-1"] + [f"next-long-password-{i}" for i in range(2, 7)]
        for old, new in zip(pwds, pwds[1:]):  # change it five times
            self.assertEqual(change(old, new).status_code, 302)
            self.client.force_login(User.objects.get(pk=u.pk))
        self.assertContains(change(pwds[-1], pwds[-3]), "You have used this password before")  # a recent one
        self.assertEqual(change(pwds[-1], pwds[0]).status_code, 302)  # older than the last 5: allowed again
        self.assertEqual(u.password_history.count(), 4)


class EnquiryOwnershipTests(TestCase):
    """Once a counsellor works on an enquiry, other counsellors don't see it and administrators can't take it
    (they see who has it and can offer a hand-over; a direct change only when that counsellor is switched off)."""

    def setUp(self):
        from django.contrib.auth.models import Permission, User
        perms = Permission.objects.filter(codename__in=["view_enquiry", "change_enquiry"])
        self.a = User.objects.create_user("own_a", "a@example.com", "a-long-password-123", is_staff=True, first_name="Pema")
        self.b = User.objects.create_user("own_b", "b@example.com", "a-long-password-123", is_staff=True, first_name="Sonam")
        for u in (self.a, self.b):
            u.user_permissions.set(perms)
        self.boss = User.objects.create_superuser("own_boss", "boss@example.com", "a-long-password-123")
        self.e = Enquiry.objects.create(full_name="Una Student", email="u@example.com", phone="+61412345678", citizenship="India")
        self.url = reverse("admin:core_enquiry_change", args=[self.e.pk])

    def test_taken_enquiry_leaves_other_counsellors(self):
        self.client.force_login(self.b)
        self.assertContains(self.client.get(reverse("admin:core_enquiry_changelist") + "?q=Una"), "Una Student")  # nobody yet: visible
        self.client.force_login(self.a)
        self.client.post(self.url, {"status": "contacted", "staff_notes": ""})
        self.e.refresh_from_db()
        self.assertEqual(self.e.assigned_to, self.a)
        self.client.force_login(self.b)
        from django.test import Client
        self.client = Client()  # a fresh browser, without Pema's "changed" message
        self.client.force_login(self.b)
        self.assertNotContains(self.client.get(reverse("admin:core_enquiry_changelist") + "?q=Una"), "Una Student")
        self.assertNotEqual(self.client.get(self.url).status_code, 200)  # its page doesn't open for them
        ho = reverse("admin:core_enquiry_handover", args=[self.e.pk])
        self.assertEqual(self.client.post(ho, {"action": "take"}).status_code, 404)
        self.e.refresh_from_db()
        self.assertEqual(self.e.assigned_to, self.a)

    def test_admin_sees_who_but_cannot_take(self):
        Enquiry.objects.filter(pk=self.e.pk).update(assigned_to=self.a)
        self.client.force_login(self.boss)
        r = self.client.get(self.url)
        self.assertContains(r, "Pema is working on it")
        self.assertNotContains(r, 'name="assigned_to"')  # no dropdown
        self.assertNotContains(r, 'value="take"')
        self.client.post(self.url, {"status": "contacted", "staff_notes": "", "assigned_to": self.boss.pk})
        self.e.refresh_from_db()
        self.assertEqual(self.e.assigned_to, self.a)  # still Pema's
        self.a.is_active = False
        self.a.save()
        self.assertContains(self.client.get(self.url), 'name="assigned_to"')  # switched off: admin can choose again


class AdminMoveTests(TestCase):
    """An administrator can move a counsellor's enquiry straight away (e.g. the counsellor is on leave); counsellors
    can't, and the administrator can't move it to themselves."""

    def setUp(self):
        from django.contrib.auth.models import Permission, User
        perms = Permission.objects.filter(codename__in=["view_enquiry", "change_enquiry"])
        self.a = User.objects.create_user("mv_a", "a@example.com", "a-long-password-123", is_staff=True, first_name="Pema")
        self.b = User.objects.create_user("mv_b", "b@example.com", "a-long-password-123", is_staff=True, first_name="Sonam")
        for u in (self.a, self.b):
            u.user_permissions.set(perms)
        self.boss = User.objects.create_superuser("mv_boss", "boss@example.com", "a-long-password-123")
        self.e = Enquiry.objects.create(full_name="Una Student", email="u@example.com", phone="+61412345678",
                                        citizenship="India", assigned_to=self.a)
        self.url = reverse("admin:core_enquiry_handover", args=[self.e.pk])

    def test_admin_moves_now(self):
        from django.core import mail
        self.client.force_login(self.boss)
        self.assertContains(self.client.get(reverse("admin:core_enquiry_change", args=[self.e.pk])), 'value="move"')
        self.client.post(self.url, {"action": "move", "ho_to": self.b.pk, "ho_note": "On leave"})
        self.e.refresh_from_db()
        self.assertEqual(self.e.assigned_to, self.b)
        self.assertTrue(self.e.events.filter(text__contains="moved this enquiry from Pema to Sonam: On leave").exists())
        self.assertEqual(sorted(m.to[0] for m in mail.outbox), ["a@example.com", "b@example.com"])

    def test_not_to_themselves_and_not_counsellors(self):
        self.client.force_login(self.boss)
        self.client.post(self.url, {"action": "move", "ho_to": self.boss.pk})
        self.e.refresh_from_db()
        self.assertEqual(self.e.assigned_to, self.a)
        self.client.force_login(self.a)
        self.assertEqual(self.client.post(self.url, {"action": "move", "ho_to": self.b.pk}).status_code, 403)
        self.e.refresh_from_db()
        self.assertEqual(self.e.assigned_to, self.a)


class HandoverListTests(TestCase):
    """Staff whose Enquiries access isn't Edit aren't offered, and administrators are told who they are."""

    def test_missing_access_is_explained(self):
        from django.contrib.auth.models import Permission, User
        a = User.objects.create_user("hl_a", "a@example.com", "a-long-password-123", is_staff=True, first_name="Pema")
        a.user_permissions.set(Permission.objects.filter(codename__in=["view_enquiry", "change_enquiry"]))
        v = User.objects.create_user("hl_v", "v@example.com", "a-long-password-123", is_staff=True, first_name="Dawa")
        v.user_permissions.set(Permission.objects.filter(codename="view_enquiry"))
        boss = User.objects.create_superuser("hl_boss", "boss@example.com", "a-long-password-123")
        e = Enquiry.objects.create(full_name="Una Student", email="u@example.com", phone="+61412345678",
                                   citizenship="India", assigned_to=a)
        self.client.force_login(boss)
        r = self.client.get(reverse("admin:core_enquiry_change", args=[e.pk]))
        self.assertContains(r, "There is no other counsellor to hand over to yet.")
        self.assertContains(r, "Enquiries access isn't Edit")
        self.assertContains(r, "Dawa")
        v.user_permissions.add(Permission.objects.get(codename="change_enquiry"))
        r = self.client.get(reverse("admin:core_enquiry_change", args=[e.pk]))
        self.assertContains(r, 'value="move"')
        self.assertNotContains(r, "Enquiries access isn't Edit")


class HistoryDisplayTests(TestCase):
    """History shows the latest 5 entries (older ones behind "Show N earlier changes") and joins quick stage changes
    by one person into one line; every change stays saved."""

    def setUp(self):
        from django.contrib.auth.models import User
        self.boss = User.objects.create_superuser("hd_boss", "boss@example.com", "a-long-password-123")
        self.e = Enquiry.objects.create(full_name="Una Student", email="u@example.com", phone="+61412345678", citizenship="India")

    def add(self, kind, text, minutes_ago, user=None):
        from datetime import timedelta
        from django.utils import timezone
        from core.models import EnquiryEvent
        ev = EnquiryEvent.objects.create(enquiry=self.e, user=user or self.boss, kind=kind, text=text)
        EnquiryEvent.objects.filter(pk=ev.pk).update(created_at=timezone.now() - timedelta(minutes=minutes_ago))

    def test_quick_stage_changes_join(self):
        from core import handover
        for i, st in enumerate(["Contacted", "New", "Contacted", "New"]):
            self.add("stage", f"Stage changed to {st}.", 100 - i * 3)  # 3 minutes apart
        self.add("stage", "Stage changed to Applied.", 10)  # much later: its own line
        h = handover.history(self.e)
        self.assertEqual([(ev.text, ev.times) for ev in h],
                         [("Stage changed to Applied.", 1), ("Stage changed to New.", 4)])
        self.assertEqual(self.e.events.count(), 5)

    def test_latest_five_then_earlier(self):
        for i in range(8):
            self.add("handover", f"Note {i}.", 200 - i * 20)
        self.client.force_login(self.boss)
        r = self.client.get(reverse("admin:core_enquiry_change", args=[self.e.pk]))
        self.assertContains(r, "Show 3 earlier changes")
        html = r.content.decode()
        self.assertLess(html.index("Note 7."), html.index("Show 3 earlier"))
        self.assertGreater(html.index("Note 0."), html.index("Show 3 earlier"))


class TickedStudyAreasTests(TestCase):
    """Layout A (decided): the college page's "What you can study here" ticks decide the website's study areas and
    levels. Programs no longer do, so deleting them (or never adding them) changes nothing on the website."""

    @classmethod
    def setUpTestData(cls):
        from django.contrib.auth.models import User
        cls.admin = User.objects.create_superuser("boss", "boss@example.com", "boss-password-123")
        cls.cst = Institution.objects.create(name="College of Science and Technology", short_name="CST")

    def post(self, offers, **extra):
        data = {"name": self.cst.name, "short_name": "CST", "website_url": "", "description": "", "parent": "",
                "town": "", "district": "", "colour": "#7A1E2C", "show_on_website": "on", "sort_order": "100",
                "slug": self.cst.slug, "intakes": "Jul", "offers": offers, **extra}
        self.client.force_login(self.admin)
        return self.client.post(reverse("admin:core_institution_change", args=[self.cst.pk]), data)

    def test_ticks_show_on_the_website_without_programs(self):
        r = self.client.get(reverse("core:home"))
        self.assertNotContains(r, "Engineering &amp; IT")
        self.assertEqual(self.post(["Engineering & IT|Bachelor", "Engineering & IT|Master", "Science|Diploma"]).status_code, 302)
        self.assertEqual(set(self.cst.offerings.values_list("field", "level")),
                         {("Engineering & IT", "Bachelor"), ("Engineering & IT", "Master"), ("Science", "Diploma")})
        self.assertFalse(Program.objects.exists())
        self.client.logout()
        home = self.client.get(reverse("core:home"))
        self.assertContains(home, "Engineering &amp; IT")
        self.assertContains(home, "Science")
        area = self.client.get(reverse("core:area", args=["engineering-it"]))
        self.assertContains(area, "Master")
        self.assertContains(area, "Jul ")  # the college's intakes
        self.assertContains(self.client.get(self.cst.get_absolute_url()), "Engineering &amp; IT")

    def test_unticking_removes_and_hidden_college_is_left_out(self):
        self.post(["Science|Diploma", "Health|Bachelor"])
        self.post(["Health|Bachelor"])
        self.assertEqual(list(self.cst.offerings.values_list("field", "level")), [("Health", "Bachelor")])
        self.client.logout()
        self.assertEqual(self.client.get(reverse("core:area", args=["science"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("core:area", args=["health"])).status_code, 200)
        Institution.objects.filter(pk=self.cst.pk).update(show_on_website=False)
        self.assertEqual(self.client.get(reverse("core:area", args=["health"])).status_code, 404)

    def test_deleting_programs_keeps_the_study_area(self):
        Offering.objects.create(institution=self.cst, field="Architecture", level="Bachelor")
        Program.objects.create(institution=self.cst, name="B.Arch", level="Bachelor", field="Architecture")
        Program.objects.all().delete()
        self.assertContains(self.client.get(reverse("core:home")), "Architecture")

    def test_admin_page_shows_the_tick_table(self):
        Offering.objects.create(institution=self.cst, field="Science", level="Master")
        self.client.force_login(self.admin)
        r = self.client.get(reverse("admin:core_institution_change", args=[self.cst.pk]))
        self.assertContains(r, "What you can study here")
        self.assertContains(r, "1 ticked")
        self.assertContains(r, 'value="Science|Master" aria-label="Science, Master&#x27;s" checked')
        self.assertNotContains(r, "Programs (optional")


class TicksFromProgramsMigrationTests(TestCase):
    """Migration 0017 ticks what each college offers from its switched-on programs and copies their intakes."""

    def test_migration_copies_programs(self):
        from importlib import import_module
        from django.apps import apps
        mig = import_module("core.migrations.0017_study_areas_ticked")
        cst = Institution.objects.create(name="CST")
        Program.objects.create(institution=cst, name="A", level="Bachelor", field="Science", intakes="Jul | open")
        Program.objects.create(institution=cst, name="B", level="Bachelor", field="Science", intakes="Jul | open\nFeb")
        Program.objects.create(institution=cst, name="C", level="Diploma", field="Health", is_active=False)
        mig.ticks_from_programs(apps, None)
        self.assertEqual(list(cst.offerings.values_list("field", "level")), [("Science", "Bachelor")])
        cst.refresh_from_db()
        self.assertEqual(cst.intakes, "Jul | open\nFeb")


class CollegePageAddressTests(TestCase):
    """No Page address box (decided): a new college's address comes from its short name (else its name) and then
    stays the same, so links keep working if the short name changes."""

    def test_address_filled_in_and_kept(self):
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.create_superuser("boss", "boss@example.com", "a-long-password-1"))
        data = {"name": "Gedu College of Business Studies", "short_name": "GCBS", "website_url": "", "description": "",
                "parent": "", "town": "", "district": "", "colour": "#7A1E2C", "show_on_website": "on",
                "sort_order": "100", "intakes": "", "slug": "hacked", "_save": "Save"}
        self.assertEqual(self.client.post(reverse("admin:core_institution_add"), data).status_code, 302)
        inst = Institution.objects.get()
        self.assertEqual(inst.slug, "gcbs")
        data["short_name"] = "GEDU"
        self.client.post(reverse("admin:core_institution_change", args=[inst.pk]), data)
        inst.refresh_from_db()
        self.assertEqual((inst.short_name, inst.slug), ("GEDU", "gcbs"))


class AdminAddressTests(TestCase):
    """The admin is at /adm/ (decided: /admin/ is the first address robots try). /admin/ answers "not found", and
    robots.txt doesn't name the admin's address (its pages ask search engines not to index them)."""

    def test_admin_at_adm(self):
        self.assertEqual(reverse("admin:index"), "/adm/")
        self.assertRedirects(self.client.get("/adm/"), "/adm/login/?next=/adm/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/adm/login/").status_code, 200)
        self.assertEqual(self.client.get("/adm/password_reset/").status_code, 200)
        for old in ("/admin/", "/admin/login/", "/admin/password_reset/"):
            self.assertEqual(self.client.get(old).status_code, 404, old)
        robots = self.client.get("/robots.txt").content.decode()
        self.assertNotIn("/adm", robots)
        self.assertIn('<meta name="robots" content="noindex, nofollow">',
                      self.client.get("/adm/login/").content.decode() + self._admin_page())

    def _admin_page(self):
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.create_superuser("boss", "boss@example.com", "a-long-password-1"))
        return self.client.get("/adm/").content.decode()


class StudyAreaPhotoTests(TestCase):
    """Study area photos (design A): uploaded on one admin page, shown across the top of the study area cards."""

    def setUp(self):
        import shutil
        import tempfile
        from django.contrib.auth.models import User
        from core.models import Offering
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, True)
        over = override_settings(MEDIA_ROOT=self.media, STORAGES=STATIC)
        over.enable(); self.addCleanup(over.disable)
        cst = Institution.objects.create(name="College of Science and Technology", short_name="CST")
        Offering.objects.create(institution=cst, field="Engineering & IT", level="Bachelor")
        self.client.force_login(User.objects.create_superuser("boss", "boss@example.com", "a-long-password-1"))
        self.url = reverse("admin:core_studyareaphoto_changelist")

    def picture(self, name="lab.jpg", fmt="JPEG"):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        buf = __import__("io").BytesIO()
        Image.new("RGB", (80, 50), (30, 90, 160)).save(buf, fmt)
        return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")

    def data(self, **files):
        from core.models import FIELDS, StudyAreaPhoto
        rows = [StudyAreaPhoto.objects.get(field=f) for f, _ in FIELDS]
        d = {"form-TOTAL_FORMS": str(len(rows)), "form-INITIAL_FORMS": str(len(rows)),
             "form-MIN_NUM_FORMS": "0", "form-MAX_NUM_FORMS": "1000"}
        qs_order = list(StudyAreaPhoto.objects.filter(pk__in=[r.pk for r in rows]).values_list("pk", flat=True))
        for i, pk in enumerate(qs_order):
            d[f"form-{i}-id"] = str(pk)
        self.order = qs_order
        return d

    def index_of(self, field):
        from core.models import StudyAreaPhoto
        return self.order.index(StudyAreaPhoto.objects.get(field=field).pk)

    def test_page_lists_every_area_without_add_or_delete(self):
        r = self.client.get(self.url)
        self.assertContains(r, "Study area photos")
        for text in ("Engineering &amp; IT", "Humanities &amp; culture", "Choose photo", "No photo yet"):
            self.assertContains(r, text)
        self.assertEqual(self.client.get(self.url + "add/").status_code, 404)

    def test_upload_shows_on_card_and_is_served(self):
        from core.models import StudyAreaPhoto
        r = self.client.get(reverse("core:home"))
        self.assertNotContains(r, "has-photo")
        self.assertNotContains(r, ">Explore</span>")  # the whole card is the link (decided)
        d = self.data()
        d[f"form-{self.index_of('Engineering & IT')}-photo"] = self.picture()
        r = self.client.post(self.url, d)
        self.assertRedirects(r, self.url)
        row = StudyAreaPhoto.objects.get(field="Engineering & IT")
        self.assertTrue(row.photo.name.startswith("area-photos/") and "lab" not in row.photo.name)
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, "ftile fc0 has-photo")
        self.assertContains(r, row.photo_url)
        r = self.client.get(reverse("core:area", args=["engineering-it"]))
        self.assertEqual(r.status_code, 200)  # no icon or photo in the area page header (decided)
        self.assertNotContains(r, "ahero-ico")
        self.assertNotContains(r, row.photo_url)
        self.client.logout()
        resp = self.client.get(row.photo_url)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("public", resp["Cache-Control"])
        self.assertEqual(self.client.get(reverse("core:area_photo", args=["business"])).status_code, 404)

    def test_wrong_file_rejected_and_remove_deletes_file(self):
        import os
        from django.core.files.uploadedfile import SimpleUploadedFile
        from core.models import StudyAreaPhoto
        i = None
        d = self.data(); i = self.index_of("Business")
        d[f"form-{i}-photo"] = SimpleUploadedFile("x.jpg", b"not a picture", content_type="image/jpeg")
        r = self.client.post(self.url, d)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(StudyAreaPhoto.objects.get(field="Business").photo)
        d = self.data(); d[f"form-{i}-photo"] = self.picture("b.png", "PNG")
        self.client.post(self.url, d)
        path = StudyAreaPhoto.objects.get(field="Business").photo.path
        self.assertTrue(os.path.exists(path))
        d = self.data(); d[f"form-{i}-photo-clear"] = "on"
        self.client.post(self.url, d)
        self.assertFalse(StudyAreaPhoto.objects.get(field="Business").photo)
        self.assertFalse(os.path.exists(path))

    def test_staff_without_access_cannot_open_it(self):
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.create_user("pema", "p@example.com", "a-long-password-1", is_staff=True))
        self.assertEqual(self.client.get(self.url).status_code, 403)


class CampusPhotoTests(LogoTests):
    """Campus photo (design A): uploaded on the admin college page, shown behind the logo on the college's card."""

    def test_upload_shows_on_cards_and_is_served(self):
        import os
        from core.models import Offering
        area = reverse("core:area", args=["engineering-it"])
        self.assertContains(self.client.get(reverse("admin:core_institution_change", args=[self.cst.pk])), "Campus photo")
        r = self.post(photo=self.png("campus.jpg", "JPEG", (120, 80)))
        self.assertEqual(r.status_code, 302)
        self.cst.refresh_from_db()
        Offering.objects.get_or_create(institution=self.cst, field="Engineering & IT", level="Bachelor")
        self.assertTrue(self.cst.photo.name.startswith("campus-photos/") and "campus" not in self.cst.photo.name[14:])
        r = self.client.get(area)
        self.assertContains(r, "ilogobox has-photo")
        self.assertContains(r, self.cst.photo_url)
        self.client.logout()
        self.assertEqual(self.client.get(self.cst.photo_url).status_code, 200)
        # hidden college: only staff see the photo
        self.cst.show_on_website = False; self.cst.save()
        self.assertEqual(self.client.get(self.cst.photo_url).status_code, 404)

    def test_wrong_file_rejected_and_remove_deletes_file(self):
        import os
        from django.core.files.uploadedfile import SimpleUploadedFile
        r = self.post(photo=SimpleUploadedFile("x.jpg", b"not a picture", content_type="image/jpeg"))
        self.assertEqual(r.status_code, 200)
        self.cst.refresh_from_db(); self.assertFalse(self.cst.photo)
        self.post(photo=self.png("c.png"))
        self.cst.refresh_from_db(); path = self.cst.photo.path
        self.assertTrue(os.path.exists(path))
        self.post(**{"photo-clear": "on"})
        self.cst.refresh_from_db()
        self.assertFalse(self.cst.photo)
        self.assertFalse(os.path.exists(path))


class HomeSlideTests(LogoTests):
    """Home page slideshow (design B): slides added in the admin show after the home page's own photo, no buttons."""

    def setUp(self):
        super().setUp()
        self.uni = Institution.objects.create(name="Royal University of Bhutan", short_name="RUB")
        self.cst.parent = self.uni; self.cst.town = "Phuentsholing"; self.cst.save()

    def add(self, **extra):
        data = {"kind": "college", "institution": self.cst.pk, "label": "", "headline": "", "is_active": "on", "show_text": "on",
                "sort_order": "100", "photo": self.png("slide.jpg", "JPEG", (160, 90)), "_save": "Save", **extra}
        return self.client.post(reverse("admin:core_homeslide_add"), data)

    def test_no_slides_keeps_the_still_home_page(self):
        r = self.client.get(reverse("core:home"))
        self.assertNotContains(r, "data-hero-slides")
        self.assertContains(r, "Study where the mountains teach too")

    def test_college_and_promo_slides_on_home_page(self):
        from core.models import HomeSlide
        self.assertContains(self.client.get(reverse("admin:core_homeslide_add")), "What it shows")
        self.assertEqual(self.add().status_code, 302)
        r = self.add(kind="promo", institution="", label="Applications open", headline="Apply between March and May")
        self.assertEqual(r.status_code, 302)
        s1, s2 = HomeSlide.objects.order_by("id")
        self.assertTrue(s1.photo.name.startswith("home-slides/"))
        self.assertIsNone(s2.institution)
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, "data-hero-slides")
        self.assertContains(r, "Study at College of Science and Technology")
        self.assertContains(r, "College of Science and Technology · Phuentsholing")
        self.assertContains(r, "Apply between March and May")
        self.assertContains(r, 'data-src="%s"' % s1.photo_url)
        self.client.logout()
        self.assertEqual(self.client.get(s1.photo_url).status_code, 200)
        # a hidden college's slide leaves the website, its photo too
        self.cst.show_on_website = False; self.cst.save()
        self.assertNotContains(self.client.get(reverse("core:home")), "Study at College")
        self.assertEqual(self.client.get(s1.photo_url).status_code, 404)

    def test_checks(self):
        from core.models import HomeSlide
        r = self.add(institution="")
        self.assertContains(r, "Choose the college this slide shows.")
        # with the words switched off the college is optional: the slide shows only its photo
        r = self.add(institution="", show_text="")
        self.assertEqual(r.status_code, 302)
        s0 = HomeSlide.objects.get()
        self.assertIn(s0, HomeSlide.live())
        self.client.logout()
        self.assertEqual(self.client.get(s0.photo_url).status_code, 200)
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.get(username="boss"))
        s0.delete()
        r = self.add(kind="promo", institution="", headline="")
        self.assertContains(r, "Write the headline for this promotion.")
        from django.core.files.uploadedfile import SimpleUploadedFile
        r = self.add(photo=SimpleUploadedFile("x.jpg", b"not a picture", content_type="image/jpeg"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(HomeSlide.objects.exists())

    def test_deleting_a_slide_removes_its_photo(self):
        import os
        from core.models import HomeSlide
        self.add()
        s = HomeSlide.objects.get(); path = s.photo.path
        self.assertTrue(os.path.exists(path))
        s.delete()
        self.assertFalse(os.path.exists(path))


class HomeSlideVideoTests(HomeSlideTests):
    """Home page slides can play a short video (MP4/WebM up to 100 MB) instead of, or as well as, a photo."""

    def mp4(self, name="clip.mp4"):
        from django.core.files.uploadedfile import SimpleUploadedFile
        return SimpleUploadedFile(name, b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 2000, content_type="video/mp4")

    def test_video_slide(self):
        from core.models import HomeSlide
        r = self.add(photo="", video=self.mp4())
        self.assertEqual(r.status_code, 302)
        s = HomeSlide.objects.get()
        self.assertTrue(s.video.name.startswith("videos/slides/"))
        home = self.client.get(reverse("core:home"))
        self.assertContains(home, '<video class="bgimg hs-img hs-photo hs-video"')
        self.assertContains(home, 'data-src="%s"' % s.video_url)
        self.client.logout()
        r = self.client.get(s.video_url, HTTP_RANGE="bytes=0-99")
        self.assertEqual(r.status_code, 206)
        self.assertEqual(r["Content-Type"], "video/mp4")
        self.cst.show_on_website = False; self.cst.save()
        self.assertEqual(self.client.get(s.video_url).status_code, 404)

    def test_words_over_the_slide_can_be_switched_off(self):
        from core.models import HomeSlide
        self.add(photo="", video=self.mp4(), show_text="on")
        s = HomeSlide.objects.get()
        self.assertTrue(s.show_text)
        self.assertContains(self.client.get(reverse("core:home")), '<p class="hs-h">%s</p>' % s.heading, html=False)
        s.show_text = False; s.save()
        home = self.client.get(reverse("core:home")).content.decode()
        self.assertNotIn('<p class="hs-h">', home)
        self.assertEqual(home.count('<div class="hs-text" aria-hidden="true">'), 1)  # an empty text slide keeps the slides in step
        # a promotion with the words switched off needs no headline
        HomeSlide.objects.all().delete()
        r = self.add(photo="", video=self.mp4(), kind="promo", institution="")
        self.assertContains(r, "Write the headline for this promotion.")
        r = self.add(photo="", video=self.mp4(), kind="promo", institution="", show_text="")
        self.assertEqual(r.status_code, 302)

    def test_needs_photo_or_video_and_a_real_video(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from core.models import HomeSlide
        self.assertContains(self.add(photo=""), "Upload a photo or a video for this slide.")
        r = self.add(photo="", video=SimpleUploadedFile("x.mp4", b"not a video at all", content_type="video/mp4"))
        self.assertContains(r, "does not look like a real MP4 video")
        self.assertFalse(HomeSlide.objects.exists())

    def test_removing_the_video_deletes_its_file(self):
        import os
        from core.models import HomeSlide
        self.add(video=self.mp4())
        s = HomeSlide.objects.get(); path = s.video.path
        r = self.client.post(reverse("admin:core_homeslide_change", args=[s.pk]), {
            "kind": "college", "institution": self.cst.pk, "label": "", "headline": "", "is_active": "on",
            "sort_order": "100", "video-clear": "on", "_save": "Save"})
        self.assertEqual(r.status_code, 302)
        s.refresh_from_db()
        self.assertFalse(s.video)
        self.assertFalse(os.path.exists(path))


class HomePhotoTests(HomeSlideTests):
    """The first slide's photo can be replaced (the built-in one is only 1080 × 810); photo sizes are shown."""

    def test_first_slide_photo(self):
        import os
        from core.models import HomePhoto
        lst = self.client.get(reverse("admin:core_homeslide_changelist"))
        self.assertContains(lst, "First slide: the home page's own photo")
        self.assertContains(lst, reverse("admin:core_homeslide_first"))
        self.assertContains(lst, "1080 × 810")
        r = self.client.post(reverse("admin:core_homeslide_first"), {"photo": self.png("big.jpg", "JPEG", (1920, 1080))})
        self.assertEqual(r.status_code, 302)
        hp = HomePhoto.current(); path = hp.photo.path
        home = self.client.get(reverse("core:home"))
        self.assertContains(home, 'class="bgimg hs-img is-on hs-photo" src="%s"' % hp.photo_url)
        self.client.logout()
        self.assertEqual(self.client.get(hp.photo_url).status_code, 200)
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.get(username="boss"))
        self.assertContains(self.client.get(reverse("admin:core_homeslide_changelist")), "1920 × 1080")
        self.client.post(reverse("admin:core_homeslide_first"), {"photo-clear": "on"})
        self.assertFalse(os.path.exists(path))
        self.assertContains(self.client.get(reverse("core:home")), 'class="bgimg hs-img is-on" src="/static/images/bhutan-campus.jpg"')

    def test_slide_photo_size_column(self):
        self.add()
        self.assertContains(self.client.get(reverse("admin:core_homeslide_changelist")), "160 × 90")

    def test_needs_change_permission(self):
        from django.contrib.auth.models import User
        u = User.objects.create_user("viewer", "v@example.com", "a-long-password-123", is_staff=True)
        self.client.force_login(u)
        self.assertEqual(self.client.get(reverse("admin:core_homeslide_first")).status_code, 403)


class IntlPhotoTests(HomeSlideTests):
    """International students header (design B): a photo from the admin fills the left of the card; none = the globe."""

    def test_intl_photo(self):
        import os
        from core.models import IntlPhoto
        self.uni.show_on_website = True; self.uni.save()
        page = reverse("core:international")
        self.assertContains(self.client.get(page), 'class="ahero-ico"')
        r = self.client.get(reverse("admin:core_intlphoto_changelist"))
        ip = IntlPhoto.current()
        self.assertRedirects(r, reverse("admin:core_intlphoto_change", args=[ip.pk]))
        url = reverse("admin:core_intlphoto_change", args=[ip.pk])
        self.assertContains(self.client.get(url), "Photo on the International students page")
        r = self.client.post(url, {"photo": self.png("s.jpg", "JPEG", (1600, 900)), "alt": "Students at a college", "_save": "Save"})
        self.assertEqual(r.status_code, 302)
        ip.refresh_from_db(); path = ip.photo.path
        self.assertTrue(ip.photo.name.startswith("intl-photos/"))
        html = self.client.get(page)
        self.assertContains(html, 'intl-hero has-photo')
        self.assertContains(html, '<img class="intl-ph" src="%s" alt="Students at a college">' % ip.photo_url, html=False)
        self.client.logout()
        self.assertEqual(self.client.get(ip.photo_url).status_code, 200)
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.get(username="boss"))
        self.client.post(url, {"photo-clear": "on", "alt": "", "_save": "Save"})
        self.assertFalse(os.path.exists(path))
        self.assertContains(self.client.get(page), 'class="ahero-ico"')


class HomePromoTests(HomeSlideTests):
    """Home page promotion (design B): a photo banner above the video beside Why choose Bhutan, off until switched on."""

    def test_promo(self):
        import os
        from core.models import HomePromo
        home = reverse("core:home")
        self.assertNotContains(self.client.get(home), 'class="whypromo"')
        r = self.client.get(reverse("admin:core_homepromo_changelist"))
        p = HomePromo.objects.get()
        self.assertFalse(p.show_on_website)
        self.assertEqual(p.link, "https://summerprogramme.dgi.edu.bt/")
        url = reverse("admin:core_homepromo_change", args=[p.pk])
        self.assertRedirects(r, url)
        self.assertContains(self.client.get(url), "Promotion above the home page video")
        data = {"tag": "Summer programme", "title": "", "text": "", "button": "Find out more",
                "link": "https://summerprogramme.dgi.edu.bt/", "show_on_website": "on", "_save": "Save"}
        self.assertContains(self.client.post(url, data), "Type a title before showing it on the website.")
        data.update(title="Test programme", text="A few words", photo=self.png("p.jpg", "JPEG", (1600, 600)))
        self.assertEqual(self.client.post(url, data).status_code, 302)
        p.refresh_from_db(); path = p.photo.path
        self.assertTrue(p.photo.name.startswith("promo-photos/"))
        html = self.client.get(home)
        self.assertContains(html, 'whyb has-video')
        self.assertContains(html, '<a class="whypromo" href="https://summerprogramme.dgi.edu.bt/" target="_blank" rel="noopener noreferrer">', html=False)
        self.assertContains(html, "Test programme")
        self.assertContains(html, p.photo_url)
        self.client.logout()
        self.assertEqual(self.client.get(p.photo_url).status_code, 200)
        HomePromo.objects.update(show_on_website=False)
        self.assertEqual(self.client.get(p.photo_url).status_code, 404)
        self.assertNotContains(self.client.get(home), 'class="whypromo"')
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.get(username="boss"))
        self.client.post(url, {**{k: v for k, v in data.items() if k not in ("photo", "show_on_website")}, "photo-clear": "on"})
        self.assertFalse(os.path.exists(path))


@override_settings(STORAGES=STATIC)
class ProgrammeMenuTests(TestCase):
    """Top menu "Programme" dropdown: links from the admin's "Programme menu" (MenuLink)."""

    def test_migration_adds_dgi_summer_programme(self):
        from core.models import MenuLink
        link = MenuLink.objects.get()
        self.assertEqual((link.title, link.url, link.is_active), ("DGI Summer Programme", "https://summerprogramme.dgi.edu.bt/", True))

    def test_menu_shows_shown_links_in_order(self):
        from core.models import MenuLink
        MenuLink.objects.create(title="Winter school", url="https://example.com/winter", sort_order=5)
        MenuLink.objects.create(title="Hidden one", url="https://example.com/hidden", is_active=False)
        MenuLink.objects.create(title="Our page", url="/international-students/", sort_order=50)
        html = self.client.get("/").content.decode()
        self.assertIn('class="navdd-btn" aria-expanded="false" aria-controls="navdd-programme">Programme', html)
        self.assertNotIn("Hidden one", html)
        self.assertLess(html.index("Winter school"), html.index("DGI Summer Programme"))
        self.assertIn('<a href="https://summerprogramme.dgi.edu.bt/" target="_blank" rel="noopener noreferrer">DGI Summer Programme', html)
        self.assertIn('<a href="/international-students/">Our page</a>', html)

    def test_no_links_no_menu(self):
        from core.models import MenuLink
        MenuLink.objects.update(is_active=False)
        self.assertNotContains(self.client.get("/"), "navdd")

    def test_admin_adds_link_and_checks_address(self):
        from django.contrib.auth.models import User

        from core.models import MenuLink
        self.client.force_login(User.objects.create_superuser("boss", "boss@example.com", "a-long-password-1"))
        add = reverse("admin:core_menulink_add")
        self.assertContains(self.client.get(add), "Link address")
        bad = self.client.post(add, {"title": "Bad", "url": "javascript:alert(1)", "sort_order": 1, "is_active": "on"})
        self.assertContains(bad, "Enter a full address starting with https://")
        ok = self.client.post(add, {"title": "Short courses", "url": "https://example.com/short", "sort_order": 20, "is_active": "on"})
        self.assertEqual(ok.status_code, 302)
        self.assertTrue(MenuLink.objects.filter(title="Short courses").exists())
        self.assertContains(self.client.get(reverse("admin:core_menulink_changelist")), "Short courses")
