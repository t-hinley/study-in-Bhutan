"""News & events and student stories (gateway stage 5, December 2026)."""
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import NewsItem, StudentStory


def day(n):
    return timezone.localdate() + timedelta(days=n)


class NewsTests(TestCase):
    def test_lists_and_home(self):
        NewsItem.objects.create(title="Applications open", summary="For July", is_active=True, published_on=day(-1))
        NewsItem.objects.create(title="Not yet", summary="x", is_active=True, published_on=day(5))
        NewsItem.objects.create(title="Hidden news", summary="x", is_active=False)
        NewsItem.objects.create(kind="event", title="Open day", summary="x", is_active=True, starts_on=day(10), place="Thimphu")
        NewsItem.objects.create(kind="event", title="Old fair", summary="x", is_active=True, starts_on=day(-10))
        r = self.client.get(reverse("core:news")).content.decode()
        self.assertIn("Applications open", r)
        self.assertNotIn("Not yet", r)
        self.assertNotIn("Hidden news", r)
        self.assertLess(r.index("Open day"), r.index("Applications open"))  # upcoming events first
        self.assertIn("Past events", r)
        self.assertIn("Old fair", r)
        home = self.client.get("/").content.decode()
        self.assertIn("Open day", home)
        self.assertIn("Applications open", home)
        self.assertNotIn("Old fair", home)
        self.assertContains(self.client.get("/sitemap.xml"), "/news-and-events/applications-open/")

    def test_detail_hidden_for_visitors_preview_for_staff(self):
        n = NewsItem.objects.create(title="Draft", summary="x")
        self.assertEqual(self.client.get(n.get_absolute_url()).status_code, 404)
        self.client.force_login(User.objects.create_superuser("boss", "b@example.com", "a-long-password-1"))
        self.assertContains(self.client.get(n.get_absolute_url()), "Draft: only staff")

    def test_event_rules(self):
        with self.assertRaises(ValidationError):
            NewsItem(kind="event", title="No date", summary="x").full_clean()
        with self.assertRaises(ValidationError):
            NewsItem(kind="event", title="Bad", summary="x", starts_on=day(5), ends_on=day(2)).full_clean()
        with self.assertRaises(ValidationError):
            NewsItem(title="Empty", is_active=True).full_clean()
        n = NewsItem.objects.create(title="News", summary="x", starts_on=day(1), place="Paro")
        self.assertEqual((n.starts_on, n.place), (None, ""))  # news has no event details

    def test_no_section_when_empty(self):
        home = self.client.get("/").content.decode()
        self.assertNotIn('id="gnews-h"', home)
        self.assertNotIn('id="gst-h"', home)

    def test_admin_add(self):
        self.client.force_login(User.objects.create_superuser("boss", "b@example.com", "a-long-password-1"))
        add = reverse("admin:core_newsitem_add")
        self.assertContains(self.client.get(add), "data-for-event")
        r = self.client.post(add, {"kind": "event", "title": "Education fair", "summary": "Meet colleges",
                                   "published_on": day(0).isoformat(), "starts_on": day(3).isoformat(),
                                   "ends_on": "", "place": "Thimphu", "body": "", "link_url": "", "is_active": "on"})
        self.assertEqual(r.status_code, 302)
        self.assertContains(self.client.get("/news-and-events/education-fair/"), "Thimphu")


class StoryTests(TestCase):
    def test_only_with_consent(self):
        StudentStory.objects.create(name="Priya", home="India", quote="Great place to learn.", consent=True, is_active=True)
        StudentStory.objects.create(name="Secret", quote="x", consent=False, is_active=False)
        r = self.client.get(reverse("core:stories"))
        self.assertContains(r, "Great place to learn.")
        self.assertNotContains(r, "Secret")
        self.assertContains(self.client.get("/"), "Student stories")
        self.assertContains(self.client.get("/student-stories/priya/"), "From India")
        self.assertEqual(self.client.get("/student-stories/secret/").status_code, 404)
        with self.assertRaises(ValidationError):
            StudentStory(name="X", quote="y", is_active=True, consent=False).full_clean()

    def test_admin_add(self):
        self.client.force_login(User.objects.create_superuser("boss", "b@example.com", "a-long-password-1"))
        add = reverse("admin:core_studentstory_add")
        self.assertContains(self.client.get(add), "They agreed to share it")
        r = self.client.post(add, {"name": "Tenzin", "home": "Nepal", "institution": "", "studies": "", "quote": "Hi",
                                   "body": "", "is_active": "on", "sort_order": 1})
        self.assertContains(r, "Only show a story the student agreed to share.")
        r = self.client.post(add, {"name": "Tenzin", "home": "Nepal", "institution": "", "studies": "", "quote": "Hi",
                                   "body": "", "consent": "on", "is_active": "on", "sort_order": 1})
        self.assertEqual(r.status_code, 302)


class NewsHeaderTests(TestCase):
    def test_header_heading_and_default_photo(self):
        r = self.client.get(reverse("core:news")).content.decode()
        self.assertIn("Stay in the loop", r)
        self.assertIn("images/bhutan-campus", r)  # no photo uploaded: the campus photo
        self.assertEqual(self.client.get(reverse("core:news_header_photo")).status_code, 404)

    def test_admin_opens_photo_page(self):
        self.client.force_login(User.objects.create_superuser("boss", "b@example.com", "a-long-password-1"))
        r = self.client.get(reverse("admin:core_newsphoto_changelist"))
        self.assertEqual(r.status_code, 302)
        self.assertContains(self.client.get(r["Location"]), "Photo on the News &amp; events page")


class WhyMenuNoFaqTests(TestCase):
    """FAQ has its own top menu item, so the Why Bhutan dropdown doesn't repeat it (December 2026, decided)."""

    def test_why_bhutan_has_no_faq_link(self):
        from core import menu
        why = next(s for s in menu.sections() if s["slug"] == "why-bhutan")
        titles = [link.title for link in why["links"]]
        self.assertNotIn("FAQ", titles)
        self.assertNotIn("News & events", titles)  # in the top strip instead (December 2026, decided)
        self.assertIn("Student stories", titles)


class NoCantFindBandTests(TestCase):
    """Section pages and the FAQ page end without a "Can't find ..." band (December 2026, decided)."""

    def test_no_band(self):
        for url in ("/educational-tours/", "/why-bhutan/", reverse("core:faq")):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            self.assertNotContains(r, "class=\"gask", msg_prefix=url)
            self.assertNotContains(r, "find what you need", msg_prefix=url)
            self.assertNotContains(r, "find your answer", msg_prefix=url)


class FindWhatYouNeedTests(TestCase):
    """Home "Find what you need" has the study area search and Scholarships only (December 2026, decided)."""

    def test_no_educational_tours_card(self):
        html = self.client.get("/").content.decode()
        box = html[html.index('class="band gfind"'):html.index('id="why"')]
        self.assertIn("Scholarships", box)
        self.assertNotIn("Educational tours", box)


class PartnerMenuSwitchTests(TestCase):
    """The admin dashboard's Top menu switch hides Partner with us from the menus (December 2026, decided)."""

    def setUp(self):
        self.boss = User.objects.create_superuser("boss", "boss@example.com", "a-long-password-123")

    def test_switch_off_and_on(self):
        from core.models import MenuSetting
        home = self.client.get("/").content.decode()
        self.assertIn("For institutions &amp; agents", home)
        self.assertIn('href="/partner-with-us/"', home[:home.index('id="main"')] if 'id="main"' in home else home)
        self.client.force_login(self.boss)
        dash = self.client.get(reverse("admin:index"))
        self.assertContains(dash, "Top menu")
        self.assertContains(dash, 'name="show_partner" checked')
        r = self.client.post(reverse("admin:menu_switch"), {})
        self.assertRedirects(r, reverse("admin:index"), fetch_redirect_response=False)
        self.assertFalse(MenuSetting.current().show_partner)
        self.client.logout()
        home = self.client.get("/").content.decode()
        self.assertNotIn("For institutions &amp; agents", home)
        foot = home[home.index('class="foot2'):]
        self.assertNotIn("Partner with us", foot)
        from core import menu
        self.assertNotIn("partner-with-us", [s["slug"] for s in menu.sections()])
        self.assertEqual(self.client.get("/partner-with-us/").status_code, 200)  # its page still opens
        self.client.force_login(self.boss)
        self.client.post(reverse("admin:menu_switch"), {"show_partner": "on"})
        self.assertTrue(MenuSetting.current().show_partner)

    def test_staff_without_access_cannot_switch(self):
        staff = User.objects.create_user("st", "st@example.com", "a-long-password-123", is_staff=True)
        self.client.force_login(staff)
        self.assertNotContains(self.client.get(reverse("admin:index")), "Top menu")
        self.assertEqual(self.client.post(reverse("admin:menu_switch"), {}).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:menu_switch")).status_code, 405)
