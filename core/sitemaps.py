from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import FIELDS, Institution, Offering, field_slug


class StaticViewSitemap(Sitemap):
    changefreq = "monthly"

    def items(self):
        return ["core:home", "core:programs", "core:international", "core:apply", "core:privacy"]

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


SITEMAPS = {"pages": StaticViewSitemap, "areas": AreaSitemap, "colleges": InstitutionSitemap}
