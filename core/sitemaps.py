from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import Institution, Program


class StaticViewSitemap(Sitemap):
    changefreq = "monthly"

    def items(self):
        return ["core:home", "core:programs", "core:apply", "core:privacy"]

    def priority(self, item):
        return {"core:home": 1.0, "core:privacy": 0.3}.get(item, 0.8)

    def location(self, item):
        return reverse(item)


class ProgramSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        return Program.objects.live().order_by("pk")

    def lastmod(self, obj):
        return obj.updated_at


class InstitutionSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.6

    def items(self):
        return Institution.objects.filter(show_on_website=True).order_by("pk")


SITEMAPS = {"pages": StaticViewSitemap, "programs": ProgramSitemap, "colleges": InstitutionSitemap}
