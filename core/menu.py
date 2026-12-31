"""The top menu's gateway sections (design option A, decided December 2026): one item per section of
`content.SECTIONS`, each opening a large dropdown with its links, and each with its own page (`views.section`).

A section's links are its built-in pages (below) followed by its information pages that are on the website
(`InfoPage.objects.live()`); Educational tours also lists the admin's "Programme menu" links (e.g. DGI Summer
Programme), which open in a new tab when they go to another website."""
from django.urls import NoReverseMatch, reverse

from . import content


class Link:
    def __init__(self, title, url, summary="", icon="page", external=False):
        self.title, self.url, self.summary, self.icon, self.external = title, url, summary, icon, external


def _home(anchor):
    return reverse("core:home") + "#" + anchor


def _builtin(slug):
    """Links to pages the site already has, per section."""
    from .models import Institution, MenuLink
    out = []
    if slug == "why-bhutan":
        out = [Link("Why study in Bhutan", _home("why"), "What makes Bhutan a good place to study.", "why-bhutan"),
               Link("Living in Bhutan", _home("living"), "Where you live, student visas and money.", "student-life"),
               Link("Student stories", reverse("core:stories"), "Students in Bhutan, in their own words.", "story")]
    elif slug == "study":
        out = [Link("Study areas", reverse("core:programs"), "What you can study, and at which colleges.", "study")]
        for uni in Institution.objects.filter(show_on_website=True, parent__isnull=True, colleges__show_on_website=True).distinct():
            out.append(Link(uni.name, uni.get_absolute_url(), "Its colleges and what you can study there.", "system"))
        if Institution.objects.filter(slug__in=content.INTL_URLS, show_on_website=True).exists():
            out.append(Link("International students", reverse("core:international"),
                            "Entry requirements, applying and fees, in short.", "why-bhutan"))
    elif slug == "plan-and-apply":
        out = [Link("How applying works", _home("how"), "The steps from choosing a study area to arrival.", "plan-and-apply"),
               Link("Contact us", reverse("core:contact"), "Our email, phone and office address.", "question")]
    elif slug == "student-life":
        out = [Link("Cost of living", _home("living"), "Rough monthly costs, in your currency.", "cost")]
    elif slug == "educational-tours":
        out = [Link(m.title, m.url, "", "educational-tours", m.external) for m in MenuLink.objects.filter(is_active=True)]
    elif slug == "partner-with-us":
        out = [Link("Contact us", reverse("core:contact"), "Get in touch about working with us.", "question")]
    return out


def sections(include_hidden=False):
    """[{slug, title, line, icon, url, links}] for every section in the top menu and footer, in menu order
    (not content.MENU_HIDDEN, unless include_hidden: the section pages)."""
    from .models import InfoPage
    hidden = hidden_sections() if not include_hidden else set()
    pages = {}
    for p in InfoPage.objects.live():
        pages.setdefault(p.section, []).append(
            Link(p.title, p.get_absolute_url(), p.summary, "page"))
    out = []
    for slug, title, line in content.SECTIONS:
        try:
            url = reverse("core:section", args=[slug])
        except NoReverseMatch:
            url = "#"
        if slug in hidden and not include_hidden:
            continue
        out.append({"slug": slug, "title": title, "line": line, "icon": content.GATE_ICONS[slug], "url": url,
                    "links": _builtin(slug) + pages.get(slug, [])})
    return out


def partner_shown():
    """Partner with us is in the menus unless switched off on the admin dashboard (MenuSetting)."""
    from .models import MenuSetting
    return MenuSetting.current().show_partner


def hidden_sections():
    """Sections left out of the top menu and footer: content.MENU_HIDDEN, plus Partner with us while switched off."""
    return set(content.MENU_HIDDEN) | (set() if partner_shown() else {"partner-with-us"})


def page_url(slug):
    """The address of a live information page by its address (any section), or ""."""
    from .models import InfoPage
    p = InfoPage.objects.live().filter(slug=slug).first()
    return p.get_absolute_url() if p else ""
