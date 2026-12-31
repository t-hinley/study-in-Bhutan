from datetime import datetime

from django.conf import settings
from django.contrib.auth import logout as auth_logout
from django.contrib.auth import views as auth_views
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from . import content
from .models import (FIELDS, LEVELS, CostItem, HomePhoto, faq_groups, HomePromo, IntlPhoto, HomeSlide, HomeVideo, Institution, Offering, Program, StudyAreaPhoto,
                     field_from_slug, field_slug)

def _common():
    return {"levels": LEVELS, "fields": [f for f, _ in FIELDS]}


def home(request):
    offers = Offering.objects.live()  # what colleges offer, ticked on their admin pages (decided: not from programs)
    tiles = _field_tiles(offers)
    return render(request, "core/home.html", {
        **_common(),
        "why": [(t, text, content.WHY_ICONS.get(t, content.WHY_ICON_DEFAULT)) for t, text in content.WHY], "steps": content.STEPS, "visa_url": content.VISA_GUIDE_URL,
        **_costs(),
        "field_tiles": tiles, "universities": _top_institutions(),
        "levels_offered": _levels_offered(offers), "video": HomeVideo.current(), "promo": HomePromo.current(),
        "slides": HomeSlide.live(), "home_photo": HomePhoto.current(),
        **_gateway(),
    })


def _gateway():
    """Home page parts for the gateway design (option A, December 2026): the six service cards and the logos of the
    colleges."""
    from .menu import page_url

    pillars = []
    for title, line, section, slug in content.PILLARS:
        url = (page_url(slug) if slug else "") or reverse("core:section", args=[section])
        icon = content.GATE_ICONS[content.PILLAR_ICONS.get(title, section)]
        pillars.append({"title": title, "line": line, "url": url, "icon": icon})
    # Colleges only: a university that runs colleges (e.g. RUB) is left out (decided December 2026).
    partners = list(Institution.objects.filter(show_on_website=True, colleges__isnull=True).distinct()
                    .order_by("parent_id", "sort_order", "name"))
    from .models import NewsItem, StudentStory
    return {"pillars": pillars, "partners": partners,
            "home_news": NewsItem.objects.news()[:3], "home_events": NewsItem.objects.upcoming_events()[:3],
            "home_stories": StudentStory.live()[:3],
            "partner_url": reverse("core:section", args=["partner-with-us"])}


def news(request):
    """News & events (`/news-and-events/`): upcoming events, then news (newest first, 12 a page), then past events."""
    from django.core.paginator import Paginator

    from .models import NewsItem, NewsPhoto
    page = Paginator(NewsItem.objects.news(), 12).get_page(request.GET.get("page"))
    header = NewsPhoto.current()
    today = timezone.localdate()
    past = NewsItem.objects.live().filter(kind=NewsItem.EVENT).filter(
        Q(ends_on__lt=today) | Q(ends_on__isnull=True, starts_on__lt=today)).order_by("-starts_on")[:6]
    return render(request, "core/news.html", {"header_photo": header.photo_url if header else "",
        "events": NewsItem.objects.upcoming_events(), "page": page, "past": past})


def news_item(request, slug):
    from .models import NewsItem
    qs = NewsItem.objects.all() if request.user.is_staff else NewsItem.objects.live()
    item = get_object_or_404(qs, slug=slug)
    more = (NewsItem.objects.upcoming_events().exclude(pk=item.pk) if item.is_event else NewsItem.objects.news().exclude(pk=item.pk))[:3]
    return render(request, "core/news_item.html", {"item": item, "more": more})


def _photo(obj, shown, request):
    """A news or story photo: only while shown (staff always, for the admin preview)."""
    if not obj.photo or not (shown or request.user.is_staff):
        raise Http404
    try:
        resp = FileResponse(obj.photo.open("rb"))
    except OSError:
        raise Http404
    resp["Cache-Control"] = "public, max-age=86400" if shown else "private, no-store"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


def news_photo(request, slug):
    from .models import NewsItem
    item = get_object_or_404(NewsItem, slug=slug)
    return _photo(item, NewsItem.objects.live().filter(pk=item.pk).exists(), request)


def stories(request):
    """Student stories (`/student-stories/`): a card per story the student agreed to share."""
    from .models import StudentStory
    return render(request, "core/stories.html", {"stories": StudentStory.live()})


def story(request, slug):
    from .models import StudentStory
    qs = StudentStory.objects.all() if request.user.is_staff else StudentStory.live()
    s = get_object_or_404(qs.select_related("institution"), slug=slug)
    return render(request, "core/story.html", {"story": s, "more": StudentStory.live().exclude(pk=s.pk)[:3]})


def story_photo(request, slug):
    from .models import StudentStory
    s = get_object_or_404(StudentStory, slug=slug)
    return _photo(s, StudentStory.live().filter(pk=s.pk).exists(), request)


def section(request, slug):
    """A gateway section's page (`/<section>/`): its built-in links and its information pages, as cards."""
    from .menu import sections
    sec = next((s for s in sections(include_hidden=True) if s["slug"] == slug), None)
    if sec is None:
        raise Http404
    return render(request, "core/section.html", {"sec": sec})


def info_page(request, section, slug):
    """An information page (admin "Information pages"); only while switched on and written. Staff can preview."""
    from .menu import sections
    from .models import InfoPage
    qs = InfoPage.objects.all() if request.user.is_staff else InfoPage.objects.live()
    page = get_object_or_404(qs, section=section, slug=slug)
    sec = next(s for s in sections(include_hidden=True) if s["slug"] == section)
    more = [link for link in sec["links"] if link.url != page.get_absolute_url()]
    return render(request, "core/info_page.html", {"page": page, "sec": sec, "more": more})


def _costs():
    """Rough monthly costs: each item's amount in every currency we have a rate for (`core/currency.py`)."""
    from . import currency
    items = list(CostItem.objects.all())
    if not items:
        return {"costs": []}
    rates, when = currency.current_rates()
    opts = currency.options(rates)
    return {"costs": [{"item": c.item, "amounts": [(code, sym, currency.amounts(c.nu_from, c.nu_to, rates).get(code, ""))
                                                   for code, sym, _n in opts]} for c in items],
            "cur_options": opts, "cur_when": when}


def international(request):
    """International students: a summary of the university's international students page, with a link to it."""
    intl = _intl()
    if not intl:
        raise Http404
    return render(request, "core/international.html", {**_common(), "intl": intl, "intl_photo": IntlPhoto.current()})


def _intl(inst=None):
    """The university whose international students page we link to: {"uni", "url"}, or None.
    With inst: only that institution (its own page). Hidden universities are left out."""
    if inst is not None:
        url = content.INTL_URLS.get(inst.slug)
        return {"uni": inst, "url": url} if url else None
    uni = Institution.objects.filter(slug__in=content.INTL_URLS, show_on_website=True).order_by("sort_order", "name").first()
    return {"uni": uni, "url": content.INTL_URLS[uni.slug]} if uni else None


def _level_labels(values):
    """Level values -> their labels, in the LEVELS order."""
    return [label for v, label in LEVELS if v in values]


def _and(items):
    """["Diploma", "Bachelor's"] -> "Diploma and Bachelor's"."""
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1] if items else ""


def _levels_offered(offers):
    used = set(offers.values_list("level", flat=True))
    return [(v, label) for v, label in LEVELS if v in used]


def _field_tiles(offers):
    """Study area tiles (home and /programs/): each area some college offers, at how many colleges, its levels."""
    rows = {}
    for field, level, inst in offers.values_list("field", "level", "institution_id"):
        r = rows.setdefault(field, {"levels": set(), "colleges": set()})
        r["levels"].add(level)
        r["colleges"].add(inst)
    photos = {p.field: p.photo_url for p in StudyAreaPhoto.objects.exclude(photo="")}
    tiles = []
    for i, (field, _) in enumerate(FIELDS):
        if field in rows:
            r = rows[field]
            tiles.append({"name": field, "slug": field_slug(field), "colleges": len(r["colleges"]),
                          "colour": "fc%d" % (i % 8), "icon": content.FIELD_ICONS.get(field, ""),
                          "levels": _level_labels(r["levels"]), "photo": photos.get(field, "")})
    return tiles


def _top_institutions():
    """Universities and stand-alone colleges that offer something (colleges of a university are counted with it)."""
    out = []
    for inst in Institution.objects.filter(show_on_website=True, parent__isnull=True).prefetch_related("colleges"):
        colleges = [c for c in inst.colleges.all() if c.show_on_website]
        if Offering.objects.live().filter(Q(institution=inst) | Q(institution__in=colleges)).exists():
            inst.college_list = colleges
            out.append(inst)
    return out


def programs(request):
    """Study areas: a tile per area (no list of programs, decided). The home page search sends ?field=&level=,
    and older links used ?field=: those go to the area's own page."""
    field = request.GET.get("field", "")
    if field in dict(FIELDS):
        url = reverse("core:area", args=[field_slug(field)])
        level = request.GET.get("level", "")
        return redirect(url + (f"?level={level}" if level in dict(LEVELS) else ""), permanent=not level)
    return render(request, "core/programs.html", {
        **_common(), "field_tiles": _field_tiles(Offering.objects.live()), "universities": _top_institutions(),
    })


def _intake_labels(colleges):
    """The intakes of these colleges, earliest first, each once (e.g. ["Jul 2027"])."""
    seen = {}
    for p in colleges:
        for i, item in enumerate(p.intake_list):
            seen.setdefault(item["label"], (i, item["label"]))
    def key(label):
        try:
            return (0, datetime.strptime(label, "%b %Y"))
        except ValueError:
            return (1, label)
    return sorted(seen, key=key)


def area(request, slug):
    """A study area's page: levels, the colleges that teach it and intakes (no program names, no form).
    An old program address (/programs/<program slug>/) moves permanently to its area."""
    field = field_from_slug(slug)
    if field is None:
        prog = Program.objects.filter(slug=slug).first()
        if prog:
            return redirect("core:area", field_slug(prog.field), permanent=True)
        raise Http404
    offers = list(Offering.objects.live().filter(field=field))
    if not offers:
        raise Http404
    by_inst = {}
    for o in offers:
        r = by_inst.setdefault(o.institution_id, {"inst": o.institution, "levels": set()})
        r["levels"].add(o.level)
    colleges = sorted(by_inst.values(), key=lambda r: (r["inst"].sort_order, r["inst"].name))
    for r in colleges:
        r["levels"] = _level_labels(r["levels"])
    level_values = {o.level for o in offers}
    area_levels = [(v, label) for v, label in LEVELS if v in level_values]
    i = [f for f, _ in FIELDS].index(field)
    tile = {"name": field, "slug": slug, "icon": content.FIELD_ICONS.get(field, ""), "colour": "fc%d" % (i % 8)}
    others = [t for t in _field_tiles(Offering.objects.live()) if t["name"] != field]
    return render(request, "core/area.html", {
        **_common(), "area": tile, "colleges": colleges,
        "levels_here": [label for _, label in area_levels], "levels_text": _and([label for _, label in area_levels]),
        "intakes": _intake_labels([r["inst"] for r in colleges]), "others": others,
    })


def contact(request):
    """Contact us (December 2026: the site is an information centre and collects no details, decided; no form):
    the office's email, phone, address and social media, all as links."""
    return render(request, "core/contact.html", {})


def old_form_page(request):
    """/apply/ (the old enquiry form) and /thank-you/ move to Contact us."""
    return redirect("core:contact", permanent=True)


def institution(request, slug):
    inst = get_object_or_404(Institution.objects.filter(show_on_website=True).select_related("parent"), slug=slug)
    colleges = list(inst.colleges.filter(show_on_website=True))
    here = Offering.objects.live().filter(Q(institution=inst) | Q(institution__in=colleges))
    rows = list(here.values_list("institution_id", "field", "level"))
    # Levels per college (chips on the cards), and "What you can study here": study areas x levels (no names).
    found, matrix = {}, {}
    for c_id, field, lv in rows:
        found.setdefault(c_id, set()).add(lv)
        matrix.setdefault(field, set()).add(lv)
    for c in colleges:
        c.levels = _level_labels(found.get(c.pk, ()))
    level_cols = [(v, label) for v, label in LEVELS if any(v in s for s in matrix.values())]
    study = [{"name": f, "slug": field_slug(f), "icon": content.FIELD_ICONS.get(f, ""), "colour": "fc%d" % (i % 8),
              "cells": [v in matrix[f] for v, _ in level_cols], "levels": _level_labels(matrix[f])}
             for i, (f, _) in enumerate(FIELDS) if f in matrix]
    return render(request, "core/institution.html", {
        **_common(), "inst": inst, "colleges": colleges, "study": study, "level_cols": level_cols,
        "levels_here": [label for _, label in level_cols],
        "intl": _intl(inst),
    })


def faq(request):
    """FAQ page (`/faq/`, top menu "FAQ"; December 2026, moved from the home page): a section per category."""
    return render(request, "core/faq.html", {"groups": faq_groups()})


def privacy(request):
    from . import airtable
    return render(request, "core/privacy.html", {"airtable_on": airtable.is_configured()})


@require_GET
def robots_txt(request):
    sitemap = request.build_absolute_uri(reverse("sitemap"))
    # The admin's address is left out on purpose (listing it would tell everyone where it is); its pages carry
    # <meta name="robots" content="noindex, nofollow"> instead.
    lines = ["User-agent: *", "Disallow: /account/", "Allow: /", f"Sitemap: {sitemap}"]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")


# ---- Admin session helpers (static/core/admin_shell.js) -----------------------------------------------------
@require_POST
def session_ping(request):
    if not (request.user.is_authenticated and request.user.is_staff):
        return HttpResponse(status=401)
    return HttpResponse(status=204)


@require_POST
def session_expire(request):
    if request.user.is_authenticated:
        auth_logout(request)
    return HttpResponse(status=204)


class PasswordResetView(auth_views.PasswordResetView):
    template_name = "registration/password_reset_form.html"
    email_template_name = "registration/password_reset_email.txt"
    subject_template_name = "registration/password_reset_subject.txt"
    success_url = reverse_lazy("password_reset_done")


class PasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    success_url = reverse_lazy("password_reset_complete")


def home_video_file(request):
    """The uploaded home page video (only while shown; staff always, for the admin)."""
    v = HomeVideo.objects.first()
    if not v or not v.video_file or not (v.show_on_website or request.user.is_staff):
        raise Http404
    return _video_response(request, v.video_file, v.video_type, v.show_on_website)


def slide_video(request, pk):
    """A home page slide's video (only while the slide is shown; staff always, for the admin)."""
    slide = get_object_or_404(HomeSlide.objects.select_related("institution"), pk=pk)
    shown = slide in HomeSlide.live()
    if not slide.video or not (shown or request.user.is_staff):
        raise Http404
    return _video_response(request, slide.video, slide.video_type, shown)


def _video_response(request, field_file, content_type, public):
    """Send an uploaded video. Browsers ask for it in parts (Range) to start quickly and to jump ahead. On the live site
    Nginx sends the file itself (X-Accel-Redirect to the internal /protected-media/ location, so the two Gunicorn
    workers aren't kept busy); locally Django does."""
    import re as _re
    from django.http import StreamingHttpResponse
    cache = "public, max-age=86400" if public else "private, no-store"
    if settings.VIDEO_X_ACCEL:
        resp = HttpResponse(content_type=content_type)
        resp["X-Accel-Redirect"] = "/protected-media/" + field_file.name
        resp["Cache-Control"] = cache
        return resp
    try:
        size = field_file.size
        fh = field_file.open("rb")
    except OSError:
        raise Http404
    start, end = 0, size - 1
    m = _re.fullmatch(r"bytes=(\d*)-(\d*)", request.headers.get("Range", "").strip())
    if m and (m.group(1) or m.group(2)):
        if m.group(1):
            start = int(m.group(1))
            end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
        else:
            start = max(size - int(m.group(2)), 0)
        if start > end or start >= size:
            fh.close()
            resp = HttpResponse(status=416)
            resp["Content-Range"] = f"bytes */{size}"
            return resp
    fh.seek(start)
    length = end - start + 1

    def chunks(remaining=length):
        try:
            while remaining > 0:
                data = fh.read(min(512 * 1024, remaining))
                if not data:
                    break
                remaining -= len(data)
                yield data
        finally:
            fh.close()

    resp = StreamingHttpResponse(chunks(), status=206 if m and (m.group(1) or m.group(2)) else 200, content_type=content_type)
    resp["Content-Length"] = str(length)
    resp["Accept-Ranges"] = "bytes"
    if resp.status_code == 206:
        resp["Content-Range"] = f"bytes {start}-{end}/{size}"
    resp["Cache-Control"] = cache
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


def area_photo(request, slug):
    """A study area's card photo (study areas are always public, so no hidden case)."""
    row = StudyAreaPhoto.objects.filter(field=field_from_slug(slug) or "").first()
    if not row or not row.photo:
        raise Http404
    try:
        resp = FileResponse(row.photo.open("rb"))
    except OSError:
        raise Http404
    resp["Cache-Control"] = "public, max-age=86400"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


def slide_photo(request, pk):
    """A home page slide's photo (only while the slide is shown; staff always, for the admin preview)."""
    slide = get_object_or_404(HomeSlide.objects.select_related("institution"), pk=pk)
    shown = slide in HomeSlide.live()
    if not slide.photo or not (shown or request.user.is_staff):
        raise Http404
    try:
        resp = FileResponse(slide.photo.open("rb"))
    except OSError:
        raise Http404
    resp["Cache-Control"] = "public, max-age=86400" if shown else "private, no-store"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


def news_header_photo(request):
    """The News & events page's header photo (admin "News & events photo"). Public."""
    from .models import NewsPhoto
    hp = NewsPhoto.current()
    if not hp or not hp.photo:
        raise Http404
    try:
        resp = FileResponse(hp.photo.open("rb"))
    except OSError:
        raise Http404
    resp["Cache-Control"] = "public, max-age=86400"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


def intl_photo(request):
    """The International students page's header photo (admin "International students photo"). Public."""
    ip = IntlPhoto.current()
    if not ip or not ip.photo:
        raise Http404
    try:
        resp = FileResponse(ip.photo.open("rb"))
    except OSError:
        raise Http404
    resp["Cache-Control"] = "public, max-age=86400"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


def home_promo_photo(request):
    """The home page promotion's photo (admin "Home page promotion"). Public while it is shown; staff can see it
    before (the admin preview)."""
    p = HomePromo.objects.first()
    shown = bool(p and HomePromo.current())
    if not p or not p.photo or not (shown or request.user.is_staff):
        raise Http404
    try:
        resp = FileResponse(p.photo.open("rb"))
    except OSError:
        raise Http404
    resp["Cache-Control"] = "public, max-age=86400" if shown else "private, no-store"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


def home_photo(request):
    """The first slide's photo (admin "First slide" on the Home page slides list). Public."""
    hp = HomePhoto.current()
    if not hp or not hp.photo:
        raise Http404
    try:
        resp = FileResponse(hp.photo.open("rb"))
    except OSError:
        raise Http404
    resp["Cache-Control"] = "public, max-age=86400"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


def institution_photo(request, slug):
    """A college's campus photo (behind its logo on its card). Hidden colleges' photos only for staff (admin preview)."""
    inst = get_object_or_404(Institution, slug=slug)
    if not inst.photo or not (inst.show_on_website or request.user.is_staff):
        raise Http404
    try:
        resp = FileResponse(inst.photo.open("rb"))
    except OSError:
        raise Http404
    resp["Cache-Control"] = "public, max-age=86400" if inst.show_on_website else "private, no-store"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


def institution_logo(request, slug):
    """A college's logo. Hidden colleges' logos are shown only to staff (for the admin preview)."""
    inst = get_object_or_404(Institution, slug=slug)
    if not inst.logo or not (inst.show_on_website or request.user.is_staff):
        raise Http404
    try:
        resp = FileResponse(inst.logo.open("rb"))
    except OSError:
        raise Http404
    resp["Cache-Control"] = "public, max-age=86400" if inst.show_on_website else "private, no-store"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp
