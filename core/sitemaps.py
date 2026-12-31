from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from . import content
from .models import FIELDS, InfoPage, NewsItem, StudentStory, Institution, Offering, field_slug


class StaticViewSitemap(Sitemap):
    changefreq = "monthly"

    def items(self):
        return ["core:home", "core:programs", "core:international", "core:contact", "core:privacy"]

    def priority(self, item):
        return {"core:home": 1.0, "core:privacy": 0.3}.get(item, 0.8)

    def location(self, item):
        return reverse(item)


class AreaSitemap(Sitemap):
    """Study area pages (programs have no pages of their own)."""
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        used = set(Offering.objects.live().values_list("field", flat=True))
        return [f for f, _ in FIELDS if f in used]

    def location(self, item):
        return reverse("core:area", args=[field_slug(item)])


class InstitutionSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.6

    def items(self):
        return Institution.objects.filter(show_on_website=True).order_by("pk")




class GatewaySitemap(Sitemap):
    """The gateway sections' pages and their information pages on the website (December 2026)."""
    changefreq = "monthly"
    priority = 0.6

    def items(self):
        return ([("section", s) for s in content.SECTION_SLUGS] + [("page", p) for p in InfoPage.objects.live().order_by("pk")]
                + [("url", "core:news"), ("url", "core:stories"), ("url", "core:faq")] + [("page", n) for n in NewsItem.objects.live().order_by("pk")]
                + [("page", s) for s in StudentStory.live().order_by("pk")])

    def location(self, item):
        kind, obj = item
        if kind == "section":
            return reverse("core:section", args=[obj])
        return reverse(obj) if kind == "url" else obj.get_absolute_url()


SITEMAPS = {"pages": StaticViewSitemap, "areas": AreaSitemap, "colleges": InstitutionSitemap, "gateway": GatewaySitemap}
