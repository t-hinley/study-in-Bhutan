"""Gateway design (option A, December 2026): top menu sections, section pages, information pages, home page parts."""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core import content
from core.models import InfoPage
from core.templatetags.infotext import infotext


class GatewayMenuTests(TestCase):
    def test_every_section_in_menu_and_footer(self):
        html = self.client.get("/").content.decode()
        for slug, title, _ in content.SECTIONS:
            if slug in content.MENU_HIDDEN:
                continue
            self.assertIn(f'aria-controls="navdd-{slug}">{title.replace("&", "&amp;")}', html)
            self.assertIn(f'href="/{slug}/"', html)

    def test_section_pages_open(self):
        for slug in content.SECTION_SLUGS:
            r = self.client.get(reverse("core:section", args=[slug]))
            self.assertEqual(r.status_code, 200, slug)
            self.assertContains(r, "Contact us")

    def test_other_addresses_not_caught(self):
        self.assertEqual(self.client.get("/not-a-section/").status_code, 404)


class InfoPageTests(TestCase):
    def test_drafts_made_switched_off(self):
        self.assertTrue(InfoPage.objects.filter(slug="visa-and-immigration", is_active=False, body="").exists())
        self.assertFalse(InfoPage.objects.live().exists())

    def test_draft_hidden_from_visitors_staff_preview(self):
        page = InfoPage.objects.get(slug="scholarships")
        self.assertEqual(self.client.get(page.get_absolute_url()).status_code, 404)
        self.assertNotContains(self.client.get("/study/"), "Scholarships</b>")
        self.client.force_login(User.objects.create_superuser("boss", "boss@example.com", "a-long-password-1"))
        self.assertContains(self.client.get(page.get_absolute_url()), "Draft: only staff")

    def test_live_page_in_menu_section_and_home(self):
        page = InfoPage.objects.get(slug="visa-and-immigration")
        page.body = "## Before you apply\n\nCheck your passport.\n\n- Photo\n- Letter"
        page.is_active = True
        page.save()
        r = self.client.get(page.get_absolute_url())
        self.assertContains(r, "<h2>Before you apply</h2>", html=False)
        self.assertContains(r, "<li>Photo</li>")
        self.assertContains(self.client.get("/plan-and-apply/"), "Visa and immigration</b>")
        home = self.client.get("/").content.decode()
        self.assertIn('href="/plan-and-apply/visa-and-immigration/"', home)  # Visa card and Student visa icon

    def test_shown_page_needs_text(self):
        page = InfoPage(section="study", title="Empty", is_active=True)
        with self.assertRaises(Exception):
            page.full_clean()

    def test_text_is_escaped(self):
        html = infotext("<script>x</script>\nSee https://example.com")
        self.assertNotIn("<script>", html)
        self.assertIn('target="_blank"', html)
        self.assertIn("<br>", html)

    def test_admin_add_page(self):
        self.client.force_login(User.objects.create_superuser("boss", "boss@example.com", "a-long-password-1"))
        add = reverse("admin:core_infopage_add")
        self.assertContains(self.client.get(add), "Menu section")
        r = self.client.post(add, {"section": "educational-tours", "title": "Gap year", "slug": "", "summary": "",
                                   "body": "Text", "is_active": "on", "sort_order": 5})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(InfoPage.objects.get(title="Gap year").slug, "gap-year")
        self.assertContains(self.client.get(reverse("admin:core_infopage_changelist")), "Gap year")
        self.assertContains(self.client.get("/educational-tours/"), "Gap year")
        self.assertContains(self.client.get("/sitemap.xml"), "/educational-tours/gap-year/")


class GatewayHomeTests(TestCase):
    def test_pillars_and_useful(self):
        html = self.client.get("/").content.decode()
        for title, *_ in content.PILLARS:
            self.assertIn(title.replace("&", "&amp;"), html)
        self.assertNotIn("Plan your studies", html)  # "Useful information" row removed
        self.assertIn("Partner with Study in Bhutan", html)


class CollegesRowTests(TestCase):
    def test_colleges_only_no_university(self):
        from core.models import Institution
        uni = Institution.objects.create(name="Royal University of Bhutan", short_name="RUB")
        Institution.objects.create(name="College of Science and Technology", short_name="CST", parent=uni)
        Institution.objects.create(name="Royal Thimphu College", short_name="RTC")
        html = self.client.get("/").content.decode()
        row = html[html.index('id="gprt-h"'):]
        row = row[:row.index("</section>")]
        self.assertIn("Colleges in Bhutan", row)
        self.assertIn("College of Science and Technology", row)
        self.assertIn("Royal Thimphu College", row)  # a stand-alone college stays
        self.assertNotIn("Royal University of Bhutan", row)
        self.assertNotIn("Where you can study", row)


class FaqPageTests(TestCase):
    def test_faq_page_menu_and_not_on_home(self):
        from core.models import Faq
        Faq.objects.create(category="visa", question="Do I need a visa?", answer="Yes.")
        Faq.objects.create(category="applying", question="When do I apply?", answer="March to May.")
        Faq.objects.create(category="life", question="Hidden one?", answer="x", is_active=False)
        r = self.client.get("/faq/").content.decode()
        self.assertIn("Do I need a visa?", r)
        self.assertNotIn("Hidden one?", r)
        self.assertLess(r.index('id="applying"'), r.index('id="visa"'))  # categories in their set order
        self.assertNotIn('id="life"', r)
        home = self.client.get("/").content.decode()
        self.assertNotIn("Do I need a visa?", home)  # moved off the home page
        nav = home[home.index("Contact us</a>"):home.index("</nav>", home.index("Contact us</a>"))]
        self.assertIn(">FAQ<", nav)
        self.assertIn('/faq/#visa">Visa and arrival', nav)
        self.assertNotIn("Student life", nav)
        self.assertContains(self.client.get("/sitemap.xml"), "/faq/")


class MenuHiddenTests(TestCase):
    def test_plan_and_apply_not_in_menu(self):
        html = self.client.get("/").content.decode()
        nav = html[html.index('<nav class="top"'):html.index("</nav>", html.index('<nav class="top"'))]
        self.assertNotIn("Plan &amp; apply", nav)
        self.assertIn("Why Bhutan", nav)
        foot = html[html.index("<footer"):]
        self.assertNotIn(">Plan &amp; apply<", foot)
        self.assertEqual(self.client.get("/plan-and-apply/").status_code, 200)  # its page stays
