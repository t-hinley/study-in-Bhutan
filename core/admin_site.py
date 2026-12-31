"""Custom-styled admin (same look and sign-in rules as the SD admins): sidebar, dashboard, profile page and
two-step sign-in with an authenticator app (core/two_step.py)."""

from django.conf import settings
from django.contrib import admin
from django.urls import path, reverse
from django.views.decorators.cache import never_cache

SITE_NAME = "Study in Bhutan"

ICONS = {
    "dashboard": '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
    "enquiry": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 6.5L12 13l8.5-6.5"/>',
    "program": '<path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11v5c0 1.5 2.7 3 6 3s6-1.5 6-3v-5"/>',
    "institution": '<path d="M3 21h18M5 21V10M19 21V10M9 21v-6h6v6M2 10l10-6 10 6"/>',
    "faq": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6V14M12 17.5h.01"/>',
    "costitem": '<circle cx="12" cy="12" r="9"/><path d="M15 9.5c-.5-1-1.6-1.5-3-1.5-1.7 0-3 .9-3 2s1.3 1.7 3 2 3 .9 3 2-1.3 2-3 2c-1.4 0-2.5-.5-3-1.5M12 6v12"/>',
    "homevideo": '<rect x="2" y="5" width="20" height="14" rx="3"/><path d="M10 9.5v5l4.5-2.5z"/>',
    "homeslide": '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 15l5-4 4 3 4-5 7 6"/><circle cx="8" cy="9" r="1.5"/>',
    "studyareaphoto": '<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="9" cy="10" r="2"/><path d="M21 16l-5-5-9 9"/>',
    "homepromo": '<path d="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1z"/><path d="M15 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>',
    "infopage": '<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
    "newsphoto": '<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="9" cy="10" r="2"/><path d="M21 16l-5-5-9 9"/>',
    "newsitem": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 8h10M7 12h10M7 16h6"/>',
    "studentstory": '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20.5l1.4-4.8A8 8 0 1 1 21 12z"/><path d="M8.5 11h7M8.5 14h4"/>',
    "menulink": '<path d="M4 6h16M4 12h10M4 18h7"/><path d="M17 15l3 3-3 3"/>',
    "intlphoto": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.5-7 8-7s8 3 8 7"/>',
    "group": '<circle cx="9" cy="8" r="3.5"/><path d="M2 20c0-3.5 3-6 7-6s7 2.5 7 6M17 5a3 3 0 0 1 0 6M22 19c0-2.5-1.5-4.5-4-5"/>',
    "authenticatordevice": '<rect x="7" y="2" width="10" height="20" rx="2"/><path d="M11 18h2"/>',
    "report": '<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 17v-3M12 17v-6M15 17v-4"/>',
    "reportdownload": '<path d="M12 3v12M7 11l5 5 5-5M4 21h16"/>',
    "site": '<path d="M14 4h6v6M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
    "default": '<rect x="4" y="4" width="16" height="16" rx="3"/>',
}


def icon(name, size=20):
    return ('<svg class="sdi" width="%d" height="%d" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>'
            % (size, size, ICONS.get(name, ICONS["default"])))


class SiteAdmin(admin.AdminSite):
    site_header = "Study in Bhutan - Admin"
    site_title = "Study in Bhutan admin"
    index_title = "Dashboard"
    enable_nav_sidebar = False  # we draw our own sidebar

    MAIN = ["institution"]
    # Not in the sidebar (December 2026, decided: the website collects no enquiries, so Enquiries, Reports and Report
    # downloads are not used; enquiries already received stay in the database and their pages still open by address).
    UNUSED = {"enquiry", "reportdownload"}
    CONTENT = ["infopage", "newsitem", "newsphoto", "studentstory", "faq", "menulink", "costitem", "homeslide", "homevideo", "homepromo", "studyareaphoto", "intlphoto"]
    SETTINGS = ["user", "authenticatordevice"]
    SHORT = {"institution": "Colleges", "infopage": "Information pages", "newsitem": "News & events", "newsphoto": "News & events photo", "studentstory": "Student stories", "menulink": "Programme menu", "costitem": "Living costs", "homevideo": "Home page video",
             "studyareaphoto": "Study area photos", "intlphoto": "International students photo", "homepromo": "Home page promotion", "homeslide": "Home page slides", "authenticatordevice": "Authenticator apps",
             "reportdownload": "Report downloads"}

    def get_urls(self):
        return [path("profile/", self.admin_view(self.profile_view), name="profile"),
                path("reports/", self.admin_view(self.reports_view), name="reports"),
                path("menu-switch/", self.admin_view(self.menu_switch_view), name="menu_switch"),
                path("two-step/", self._page("verify", signed_in=False), name="two_step"),
                path("two-step/setup/", self._page("setup", signed_in=False), name="two_step_setup"),
                path("two-step/backup-codes/", self._page("codes"), name="two_step_codes"),
                path("two-step/backup-codes/new/", self._page("new_codes"), name="two_step_new_codes"),
                path("two-step/new-phone/", self._page("new_phone"), name="two_step_new_phone")] + super().get_urls()

    def _page(self, name, signed_in=True):
        from . import two_step

        def view(request):
            return getattr(two_step, name)(request, self)
        view = never_cache(view)
        # The code pages are shown before the person is signed in, so they are not wrapped in admin_view.
        return self.admin_view(view) if signed_in else view

    def login(self, request, extra_context=None):
        """Pause sign-in after repeated failures; with two-step on, a correct password leads to the code step."""
        from django.shortcuts import render

        from . import security, two_step
        extra_context = {"site_name": SITE_NAME, **(extra_context or {})}
        if request.method == "POST" and security.login_blocked(request):
            security.logger.warning("Admin sign-in paused for %s (too many failures)", security.client_ip(request))
            return render(request, "admin/login.html", {
                "blocked": "Too many failed sign-in attempts. Please wait 15 minutes and try again.",
                "site_name": SITE_NAME}, status=429)
        self.login_form = two_step.AdminLoginForm  # "username or email" wording
        return self._login(request, extra_context)

    def _login(self, request, extra_context):
        from django.contrib.auth import REDIRECT_FIELD_NAME
        from django.http import HttpResponseRedirect

        from . import two_step
        if not settings.ADMIN_TWO_FACTOR:
            return super().login(request, extra_context)
        if request.method == "GET" and self.has_permission(request):
            return HttpResponseRedirect(reverse("admin:index", current_app=self.name))
        context = {**self.each_context(request), "title": "Log in", "subtitle": None,
                   "app_path": request.get_full_path(), "username": request.user.get_username()}
        if REDIRECT_FIELD_NAME not in request.GET and REDIRECT_FIELD_NAME not in request.POST:
            context[REDIRECT_FIELD_NAME] = reverse("admin:index", current_app=self.name)
        context.update(extra_context)
        request.current_app = self.name
        return two_step.TwoStepLoginView.as_view(
            extra_context=context, authentication_form=two_step.AdminLoginForm,
            template_name="admin/login.html")(request)

    def logout(self, request, extra_context=None):
        if request.method == "POST":
            from django.contrib.auth import logout as auth_logout
            from django.shortcuts import redirect
            auth_logout(request)
            return redirect("admin:login")
        return super().logout(request, extra_context)

    def reports_view(self, request):
        """Reports page (administrators only, like SD Education): choose a report, dates and file type, download.
        Every download is recorded (`reports.record`)."""
        from django.core.exceptions import PermissionDenied
        from django.template.response import TemplateResponse

        from . import reports
        if not request.user.is_superuser:
            raise PermissionDenied
        form = reports.ReportForm(request.GET or None)
        if request.GET and form.is_valid():
            d = form.cleaned_data
            rep = reports.build(d["report"], d["date_from"], d["date_to"])
            reports.record(request, d["report"], d["fmt"], d["date_from"], d["date_to"], len(rep["rows"]))
            return reports.response(rep, d["fmt"])
        chosen_report = form["report"].value() or reports.ENQUIRIES
        chosen_fmt = form["fmt"].value() or "csv"
        cards = [{"value": v, "title": reports.REPORT_CARDS[v][0], "help": reports.REPORT_CARDS[v][1],
                  "icon": reports.REPORT_CARDS[v][2], "checked": v == chosen_report} for v, _ in reports.REPORTS]
        formats = [{"value": v, "title": reports.FORMAT_CARDS[v][0], "help": reports.FORMAT_CARDS[v][1],
                    "checked": v == chosen_fmt} for v, _ in reports.FORMATS]
        return TemplateResponse(request, "admin/reports.html", {
            **self.each_context(request), "title": "Reports", "form": form,
            "report_cards": cards, "format_cards": formats})

    def profile_view(self, request):
        from django.template.response import TemplateResponse

        from . import backup_codes
        user = request.user
        device = getattr(user, "authenticator", None)
        return TemplateResponse(request, "admin/profile.html", {
            **self.each_context(request), "title": "Profile",
            "p_name": user.get_full_name() or user.get_username(), "p_email": user.email,
            "p_joined": user.date_joined, "p_active": user.is_active,
            "p_role": "Administrator" if user.is_superuser else "Staff", "p_last_login": user.last_login,
            "p_two_step_on": settings.ADMIN_TWO_FACTOR, "p_authenticator": device,
            "p_backup_left": backup_codes.remaining(device),
        })

    def each_context(self, request):
        ctx = super().each_context(request)
        if request.user.is_authenticated and request.user.is_staff:
            ctx["sd_nav"] = self._nav(request)
            ctx["sd_icon_site"] = icon("site")
        return ctx

    def _nav(self, request):
        found = {}
        for app in self.get_app_list(request):
            for m in app["models"]:
                found[m["object_name"].lower()] = m

        def items(keys):
            out = []
            for k in keys:
                m = found.get(k)
                if m and m.get("admin_url"):
                    out.append({"label": self.SHORT.get(k, m["name"]), "url": m["admin_url"], "icon": icon(k),
                                "active": request.path.startswith(m["admin_url"])})
            return out

        dash = {"label": "Dashboard", "url": reverse("admin:index"), "icon": icon("dashboard"),
                "active": request.path == reverse("admin:index")}
        main = [dash] + items(self.MAIN)
        known = set(self.MAIN + self.CONTENT + self.SETTINGS) | self.UNUSED
        rest = items(self.CONTENT) + items(self.SETTINGS) + items([k for k in found if k not in known])
        return {"main": main, "rest": rest}

    def menu_switch_view(self, request):
        """The dashboard's "Top menu" switch (December 2026, decided): Partner with us on or off. Administrators, and
        staff with "Top menu" access Edit; POST only."""
        from django.contrib import messages
        from django.core.exceptions import PermissionDenied
        from django.http import HttpResponseNotAllowed
        from django.shortcuts import redirect

        from .models import MenuSetting
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        if not request.user.has_perm("core.change_menusetting"):
            raise PermissionDenied
        row = MenuSetting.objects.first() or MenuSetting()
        row.show_partner = request.POST.get("show_partner") == "on"
        row.save()
        messages.success(request, "Partner with us is now " + ("shown in" if row.show_partner else "hidden from")
                         + " the menu.")
        return redirect("admin:index")

    def index(self, request, extra_context=None):
        """Dashboard (December 2026, decided: the website collects no enquiries, so no enquiry cards or lists): what is
        on the website, a card each, linking to its list for staff who can open it."""
        from .models import Faq, InfoPage, Institution, MenuSetting, NewsItem, Offering, StudentStory
        user = request.user

        def link(model):
            name = model._meta.model_name
            if user.has_perm(f"core.view_{name}") or user.has_perm(f"core.change_{name}"):
                return reverse(f"admin:core_{name}_changelist")
            return ""

        cards = [
            ("Colleges", Institution.objects.filter(show_on_website=True).count(), link(Institution), "institution",
             "Shown on the website"),
            ("Study areas", Offering.objects.live().values("field").distinct().count(), link(Institution), "program",
             "Ticked by the colleges"),
            ("Information pages", InfoPage.objects.live().count(), link(InfoPage), "infopage", "Written and shown"),
            ("News & events", NewsItem.objects.live().count(), link(NewsItem), "newsitem", "Shown on the website"),
            ("Student stories", StudentStory.live().count(), link(StudentStory), "studentstory", "Shown on the website"),
            ("FAQs", Faq.objects.filter(is_active=True).count(), link(Faq), "faq", "Shown on the website"),
        ]
        extra_context = {**(extra_context or {}),
                         "cards": [{"label": a, "n": n, "url": u, "icon": icon(i, 22), "hint": h}
                                   for a, n, u, i, h in cards],
                         "menu_view": user.has_perm("core.view_menusetting") or user.has_perm("core.change_menusetting"),
                         "menu_edit": user.has_perm("core.change_menusetting"),
                         "menu_setting": MenuSetting.current()}
        return super().index(request, extra_context)
