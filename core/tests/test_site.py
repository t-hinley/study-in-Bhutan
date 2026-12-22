from datetime import date, timedelta
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import Enquiry, Institution, Program, parse_intakes

STATIC = {"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
          "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
PERSON = {"full_name": "Ana Ruiz", "email": "ana@example.com", "phone": "+34 612 345 678", "citizenship": "Spain"}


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
        self.assertEqual(self.client.get(self.hidden.get_absolute_url()).status_code, 404)

    def test_dropdowns_use_our_list(self):
        # Same dropdown design as SD Education: dropdown.js replaces the browser's list on the website.
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, "core/dropdown.js"); self.assertContains(r, "core/dropdown.css")
        self.assertContains(r, "core/checkbox.css")

    def test_slugs_use_short_name(self):
        self.assertEqual(self.civil.slug, "cst-bachelor-of-engineering-in-civil-engineering")
        self.assertEqual(self.uni.slug, "rub")

    def test_search_filter_and_sort(self):
        def names(**params):
            return [p.name for p in self.client.get("/programs/", params).context["programs"]]
        self.assertEqual(names(), [self.ba.name, self.civil.name])
        self.assertEqual(names(q="civil engineering"), [self.civil.name])
        self.assertEqual(names(q="Thimphu"), [self.ba.name])
        self.assertEqual(names(q="RUB"), [self.civil.name])  # by the university's short name
        self.assertEqual(names(field="Engineering & IT"), [self.civil.name])
        self.assertEqual(names(college="rub"), [self.civil.name])  # a university includes its colleges
        self.assertEqual(names(sort="fee"), [self.ba.name, self.civil.name])
        self.assertEqual(names(sort="deadline"), [self.ba.name, self.civil.name])
        self.assertEqual(names(level="Master"), [])
        self.assertNotIn(self.hidden.name, names())

    def test_home_shows_field_tiles_not_programs(self):
        r = self.client.get("/")
        self.assertContains(r, 'class="ftile fc0"')  # Engineering & IT, the first field
        self.assertContains(r, "/programs/?field=Engineering%20%26%20IT")
        self.assertContains(r, "/programs/?field=Humanities%20%26%20culture")
        self.assertNotContains(r, "/programs/?field=Health")  # no programs in that field
        self.assertContains(r, "Not sure yet?")
        self.assertNotContains(r, self.civil.name)  # programs are no longer listed on the home page

    def test_programs_page_layout(self):
        r = self.client.get("/programs/")
        self.assertContains(r, 'class="fcard"')  # filter card in the header band
        self.assertContains(r, "All <b>2</b> programs")
        self.assertNotContains(r, "Clear filters")
        self.assertContains(r, "Not sure which program suits you?")
        self.assertContains(r, "Details of " + self.ba.name)
        r = self.client.get("/programs/", {"level": "Master"})
        self.assertContains(r, "<b>0</b> of 2 programs match")
        self.assertContains(r, "Clear filters")

    def test_university_page_lists_colleges(self):
        r = self.client.get(self.uni.get_absolute_url())
        self.assertContains(r, "College of Science and Technology")
        self.assertContains(r, "1 program")
        # SD Education-style layout: header panel with facts and buttons, college cards with level chips.
        self.assertContains(r, 'class="ihero"')
        self.assertContains(r, "<b>1</b> college")
        self.assertContains(r, "<span>Bachelor&#x27;s</span>", html=False)
        self.assertContains(r, "View college")
        self.assertContains(r, "See all programs")
        self.assertContains(r, "Interested in RUB?")

    def test_college_page_lists_its_programs(self):
        r = self.client.get(self.cst.get_absolute_url())
        self.assertContains(r, "Part of")
        self.assertContains(r, self.civil.name)
        self.assertContains(r, 'href="#programs"')  # "View programs" jumps down; programs are on this page
        self.assertNotContains(r, '<div class="inst">')  # cards don't repeat the college's own name

    def test_apply_saves_and_emails(self):
        r = self.client.post(self.civil.get_absolute_url(), {**PERSON, "intake": "Jul 2099"})
        self.assertRedirects(r, reverse("core:thanks"), fetch_redirect_response=False)
        e = Enquiry.objects.get()
        self.assertEqual(e.program, self.civil)
        self.assertEqual(e.program_name, "Bachelor of Engineering in Civil Engineering, College of Science and Technology")
        self.assertEqual(e.phone, "+34612345678")
        self.assertEqual(e.intake, "Jul 2099")
        self.assertEqual([m.to for m in mail.outbox], [["team@example.com"], ["ana@example.com"]])
        self.assertIn("Jul 2099", mail.outbox[0].body)
        self.assertContains(self.client.get(reverse("core:thanks")), "Thank you, we have your enquiry")
        # The thank-you page is shown once.
        self.assertRedirects(self.client.get(reverse("core:thanks")), reverse("core:home"))

    def test_apply_needs_intake_and_good_phone(self):
        r = self.client.post(self.civil.get_absolute_url(), {**PERSON, "phone": "0412 345 678"})
        self.assertEqual(r.status_code, 400)
        self.assertContains(r, "Choose an intake, or Not sure yet.", status_code=400)
        self.assertContains(r, "Start with + and your country code", status_code=400)
        self.assertFalse(Enquiry.objects.exists())
        self.client.post(self.civil.get_absolute_url(), {**PERSON, "intake": "Not sure yet"})
        self.assertEqual(Enquiry.objects.get().intake, "Not sure yet")

    def test_program_without_intakes_has_no_intake_question(self):
        r = self.client.get(self.ba.get_absolute_url())
        self.assertNotContains(r, "Which intake?")
        self.assertRedirects(self.client.post(self.ba.get_absolute_url(), PERSON), reverse("core:thanks"))

    def test_general_enquiry(self):
        self.client.post("/apply/", {**PERSON, "message": "Which college is best for IT?"})
        e = Enquiry.objects.get()
        self.assertIsNone(e.program)
        self.assertIn("General enquiry", mail.outbox[0].subject)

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

    def test_past_deadline_is_marked(self):
        Program.objects.filter(pk=self.ba.pk).update(apply_by=date.today() - timedelta(days=1))
        self.assertContains(self.client.get(self.ba.get_absolute_url()), "deadline has passed")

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
