from django.contrib.auth import logout as auth_logout
from django.contrib.auth import views as auth_views
from django.db.models import Count, F, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_GET, require_POST

from . import content, security
from .forms import EnquiryForm
from .models import FIELDS, LEVELS, CostItem, Faq, Institution, Program
from .notifications import send_student_email, send_team_email

SORTS = [("name", "Name"), ("fee", "Lowest fee"), ("deadline", "Nearest deadline")]


def _common():
    return {"levels": LEVELS, "fields": [f for f, _ in FIELDS]}


def home(request):
    programs = Program.objects.live()
    return render(request, "core/home.html", {
        **_common(),
        "why": content.WHY, "steps": content.STEPS, "visa_url": content.VISA_GUIDE_URL,
        "faqs": Faq.objects.filter(is_active=True), "costs": CostItem.objects.all(),
        "program_count": programs.count(),
        "institution_count": Institution.objects.filter(show_on_website=True, programs__is_active=True).distinct().count(),
        "field_tiles": _field_tiles(programs),
        "universities": _top_institutions(),
    })


def _field_tiles(programs):
    """Home page tiles: each field of study with programs, how many, at how many colleges, and its levels."""
    names, order = dict(LEVELS), [v for v, _ in LEVELS]
    rows = {}
    for field, level, inst in programs.values_list("field", "level", "institution_id"):
        r = rows.setdefault(field, {"n": 0, "levels": set(), "colleges": set()})
        r["n"] += 1
        r["levels"].add(level)
        r["colleges"].add(inst)
    tiles = []
    for i, (field, _) in enumerate(FIELDS):
        if field in rows:
            r = rows[field]
            tiles.append({"name": field, "n": r["n"], "colleges": len(r["colleges"]), "colour": "fc%d" % (i % 8),
                          "icon": content.FIELD_ICONS.get(field, ""),
                          "levels": [names[v] for v in order if v in r["levels"]]})
    return tiles


def _top_institutions():
    """Universities and stand-alone colleges with programs (colleges of a university are counted with it)."""
    out = []
    for inst in Institution.objects.filter(show_on_website=True, parent__isnull=True).prefetch_related("colleges"):
        colleges = [c for c in inst.colleges.all() if c.show_on_website]
        n = Program.objects.live().filter(Q(institution=inst) | Q(institution__in=colleges)).count()
        if n:
            inst.program_total, inst.college_list = n, colleges
            out.append(inst)
    return out


def _sorted(qs, sort):
    if sort == "fee":
        return qs.order_by(F("fee_usd").asc(nulls_last=True), "name")
    if sort == "deadline":
        return qs.order_by(F("apply_by").asc(nulls_last=True), "name")
    return qs.order_by("name")


def search_programs(params):
    """Programs matching ?q=&level=&field=&college=&sort= (every word of q must match somewhere)."""
    qs = Program.objects.live()
    for word in params.get("q", "").split()[:8]:
        qs = qs.filter(Q(name__icontains=word) | Q(institution__name__icontains=word)
                       | Q(institution__short_name__iexact=word) | Q(institution__town__icontains=word)
                       | Q(institution__district__icontains=word) | Q(field__icontains=word)
                       | Q(institution__parent__name__icontains=word) | Q(institution__parent__short_name__iexact=word))
    if params.get("level") in dict(LEVELS):
        qs = qs.filter(level=params["level"])
    if params.get("field") in dict(FIELDS):
        qs = qs.filter(field=params["field"])
    college = params.get("college", "")
    if college:
        qs = qs.filter(Q(institution__slug=college) | Q(institution__parent__slug=college))
    sort = params.get("sort") if params.get("sort") in dict(SORTS) else "name"
    return _sorted(qs, sort), sort


def programs(request):
    found, sort = search_programs(request.GET)
    picked = {k: request.GET.get(k, "") for k in ("q", "level", "field", "college")}
    college = Institution.objects.filter(slug=picked["college"], show_on_website=True).first() if picked["college"] else None
    colleges = Institution.objects.filter(show_on_website=True, programs__is_active=True).distinct().order_by("name")
    return render(request, "core/programs.html", {
        **_common(), "programs": found, "sort": sort, "sorts": SORTS, "picked": picked, "college": college,
        "total": Program.objects.live().count(), "filtered": any(picked.values()),
        "colleges": colleges, "college_count": len(colleges),
    })


def program(request, slug):
    prog = get_object_or_404(Program.objects.live(), slug=slug)
    return _apply(request, prog, "core/program.html", {
        "program": prog,
        "similar": Program.objects.live().filter(field=prog.field).exclude(pk=prog.pk).order_by("name")[:3],
    })


def apply(request):
    """General enquiry, for students who haven't chosen a program yet."""
    return _apply(request, None, "core/apply.html", {})


def _apply(request, prog, template, extra):
    form = EnquiryForm(program=prog)
    status = 200
    if request.method == "POST":
        form = EnquiryForm(request.POST, program=prog)
        if form.is_valid() and request.POST.get("website"):
            return redirect("core:thanks")  # honeypot filled: a robot. Pretend it worked, save nothing.
        if form.is_valid() and not security.submission_allowed(request, "enquiry"):
            form.add_error(None, security.FORM_LIMIT_MESSAGE)
            status = 429
        elif form.is_valid():
            enquiry = form.save()
            security.record_submission(request, "enquiry")
            send_team_email(enquiry, request)
            send_student_email(enquiry, request)
            request.session["enquiry_sent"] = enquiry.program_name or ""
            return redirect("core:thanks")
        else:
            status = 400
    return render(request, template, {**_common(), **extra, "form": form}, status=status)


def thanks(request):
    if "enquiry_sent" not in request.session:
        return redirect("core:home")
    return render(request, "core/thanks.html", {"program_name": request.session.pop("enquiry_sent")})


def institution(request, slug):
    inst = get_object_or_404(Institution.objects.filter(show_on_website=True).select_related("parent"), slug=slug)
    colleges = list(inst.colleges.filter(show_on_website=True).annotate(
        n=Count("programs", filter=Q(programs__is_active=True))))
    programs = list(Program.objects.live().filter(institution=inst).order_by("level", "name"))
    # Study levels per college (chips on the cards) and for the page header, in the LEVELS order.
    order = [v for v, _ in LEVELS]
    names = dict(LEVELS)
    found = {}
    for c_id, lv in Program.objects.live().filter(institution__in=colleges).values_list("institution_id", "level"):
        found.setdefault(c_id, set()).add(lv)
    for c in colleges:
        c.levels = [names[v] for v in order if v in found.get(c.pk, ())]
    all_levels = set().union(*found.values(), {p.level for p in programs})
    return render(request, "core/institution.html", {
        **_common(), "inst": inst, "colleges": colleges, "programs": programs,
        "levels_here": [names[v] for v in order if v in all_levels],
        "program_count": len(programs) + sum(c.n for c in colleges),
    })


def privacy(request):
    return render(request, "core/privacy.html")


@require_GET
def robots_txt(request):
    sitemap = request.build_absolute_uri(reverse("sitemap"))
    lines = ["User-agent: *", "Disallow: /admin/", "Disallow: /account/", "Allow: /", f"Sitemap: {sitemap}"]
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
