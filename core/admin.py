import os

from django import forms
from django.contrib import admin
from django.db.models import Q, Count
from django.urls import reverse
from django.utils.html import format_html

from .admin_lists import FilterBarMixin
from . import airtable
from .models import (FIELDS, LEVELS, AuthenticatorDevice, CostItem, MenuLink, Document, Enquiry, Faq, HomePhoto, HomeSlide, HomePromo, HomeVideo, InfoPage, Institution, NewsItem, NewsPhoto, StudentStory, IntlPhoto, Offering,
                     StudyAreaPhoto,
                     ReportDownload)


class AssignedFilter(admin.SimpleListFilter):
    title = "Assigned to"
    parameter_name = "assigned"

    def lookups(self, request, model_admin):
        return [("me", "Me"), ("none", "Nobody yet"), ("offered", "Offered to me")]

    def queryset(self, request, queryset):
        if self.value() == "me":
            return queryset.filter(assigned_to=request.user)
        if self.value() == "none":
            return queryset.filter(assigned_to__isnull=True)
        if self.value() == "offered":
            return queryset.filter(handover_to=request.user)
        return queryset


class EnquiryAdminForm(forms.ModelForm):
    """Enquiry page in the admin: the progress boxes, plus the student's email and mobile number for administrators only
    (decided: to correct a mistake in the form; counsellors see them read only, `EnquiryAdmin.get_readonly_fields`)."""

    class Meta:
        model = Enquiry
        fields = ("status", "assigned_to", "staff_notes", "email", "phone")
        widgets = {"staff_notes": forms.Textarea(attrs={"rows": 6, "placeholder": "Calls, emails, documents received, next step"}),
                   "phone": forms.TextInput(attrs={"inputmode": "tel", "autocomplete": "off", "placeholder": "+61412345678",
                                                   "aria-label": "Correct mobile number"})}

    email = forms.CharField(label="Email", max_length=254,  # checked below with the website form's own rule and message
                            widget=forms.EmailInput(attrs={"maxlength": 254, "autocomplete": "off",
                                                           "aria-label": "Correct email"}))

    def clean_email(self):
        from .forms import EMAIL_ERROR, EMAIL_RE
        value = (self.cleaned_data.get("email") or "").strip().lower()
        if len(value) > 254 or not EMAIL_RE.match(value):
            raise forms.ValidationError(EMAIL_ERROR)
        return value

    def clean_phone(self):
        """With its country code, as the form saves it (+61412345678). Left empty only if it was empty already."""
        from .phones import clean_international
        value = (self.cleaned_data.get("phone") or "").strip()
        if not value:
            if self.instance.phone:
                raise forms.ValidationError("Enter the mobile number with its country code, for example +61412345678.")
            return ""
        return clean_international(value)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "assigned_to" in self.fields:
            widget = self.fields["assigned_to"].widget
            self.fields["assigned_to"].widget = getattr(widget, "widget", widget)  # no add/edit icons
            self.fields["assigned_to"].empty_label = "Nobody yet"
            self.fields["assigned_to"].label_from_instance = lambda u: u.get_full_name() or u.username
            self.fields["assigned_to"].label = "Counsellor"
        if "status" in self.fields:
            self.fields["status"].label = "Stage"
        if "staff_notes" in self.fields:
            self.fields["staff_notes"].help_text = ""


@admin.action(description="Send selected enquiries to Airtable again")
def send_to_airtable(modeladmin, request, queryset):
    from django.contrib import messages
    if not airtable.is_configured():
        modeladmin.message_user(request, "Airtable is not set up (AIRTABLE_TOKEN and AIRTABLE_BASE_ID are empty), "
                                         "so nothing was sent.", messages.ERROR)
        return
    sent = failed = 0
    for pk in queryset.values_list("pk", flat=True):
        if airtable.push(pk, look_up=True):
            sent += 1
        else:
            failed += 1
    modeladmin.message_user(request, f"{sent} enquiry(s) sent to Airtable.", messages.SUCCESS if sent else messages.INFO)
    if failed:
        modeladmin.message_user(request, f"{failed} could not be sent. Open one to see the Airtable error.",
                                messages.WARNING)


@admin.register(Enquiry)
class EnquiryAdmin(FilterBarMixin, admin.ModelAdmin):
    """Cards page (`admin/core/enquiry/change_form.html`): the student, what they want to study, their message;
    side panel Progress (Stage, Counsellor, Staff notes, Save) with Email / Call links."""
    form = EnquiryAdminForm
    change_form_template = "admin/core/enquiry/change_form.html"
    list_display = ("full_name", "subject_cell", "citizenship", "status", "assigned_to", "created_at")
    list_filter = ("status", AssignedFilter, "field", "level", "created_at")
    actions = [send_to_airtable]  # administrators only, and only with Airtable (get_actions); no delete action (decided)
    list_editable = ("status",)
    search_fields = ("full_name", "email", "phone", "program_name", "citizenship")
    list_tabs = (("All", {}, ""), ("New", {"status__exact": Enquiry.NEW}, "warn"), ("Assigned to me", {"assigned": "me"}, ""),
                 ("Nobody yet", {"assigned": "none"}, ""), ("Offered to me", {"assigned": "offered"}, "warn"))
    primary_filters = ("status", "assigned", "field", "level")

    def get_list_tabs(self, request):
        """Counsellors get Nobody yet, Assigned to me and Offered to me only (design option A, decided: All and New
        repeated the other tabs and confused them); Nobody yet opens by default. Stages are picked with the Stage filter."""
        if request.user.is_superuser:
            return self.list_tabs
        tabs = {tab[0]: tab for tab in self.list_tabs}
        return tuple(tabs[k] for k in ("Nobody yet", "Assigned to me", "Offered to me"))

    def changelist_view(self, request, extra_context=None):
        if request.method == "GET" and not request.GET and not request.user.is_superuser:
            from django.shortcuts import redirect
            return redirect(f"{request.path}?assigned=none")  # counsellors start on Nobody yet
        return super().changelist_view(request, extra_context)

    filter_titles = {"status": "Stage", "field": "Study area", "level": "Level", "created_at": "Received"}
    list_title = "Enquiries"
    list_subtitle = "Students who sent the enquiry form"
    search_placeholder = "Search name, email, phone or citizenship…"
    readonly_fields = ("field", "level", "program", "program_name", "full_name", "email", "residence", "phone", "citizenship", "intake",
                       "education", "english", "message", "created_at", "updated_at")
    fieldsets = (
        ("Progress", {"fields": ("status", "assigned_to", "staff_notes")}),
        ("What they want to study", {"fields": ("field", "level")}),
        ("From the old program pages", {"fields": ("program", "program_name", "intake"), "classes": ("collapse",)}),
        ("Student", {"fields": ("full_name", "email", "residence", "phone", "citizenship", "education", "english", "message")}),
        ("Dates", {"fields": ("created_at", "updated_at")}),
    )

    @admin.display(description="Wants to study", ordering="field")
    def subject_cell(self, obj):
        return obj.subject

    def get_fieldsets(self, request, obj=None):
        sets = super().get_fieldsets(request, obj)
        if obj and not (obj.program_id or obj.program_name or obj.intake):
            sets = [s for s in sets if s[0] != "From the old program pages"]  # only older enquiries have these
        return sets

    def get_readonly_fields(self, request, obj=None):
        """Only administrators choose the counsellor directly; counsellors take on or hand over (core/handover.py)."""
        ro = tuple(super().get_readonly_fields(request, obj))
        if request.user.is_superuser:  # administrators can correct the email and mobile number (decided)
            ro = tuple(f for f in ro if f not in ("email", "phone"))
        if not request.user.is_superuser or self.locked(obj):
            return ro + ("assigned_to",)
        return ro

    @staticmethod
    def locked(obj):
        """A counsellor who can still sign in is working on it: administrators see who, but don't take it or pick
        someone else; they offer a hand-over instead (decided). If that counsellor is switched off, an administrator
        can choose the counsellor directly, so no enquiry is stuck."""
        return bool(obj and obj.assigned_to_id and obj.assigned_to.is_active)

    def get_queryset(self, request):
        """Counsellors see only their own enquiries, ones nobody has yet and ones offered to them (decided): once a
        counsellor is working on an enquiry it disappears from the other counsellors' lists and pages. Administrators
        see every enquiry and who is working on it."""
        qs = super().get_queryset(request).select_related("assigned_to")
        if request.user.is_superuser:
            return qs
        u = request.user
        return qs.filter(Q(assigned_to=u) | Q(assigned_to__isnull=True) | Q(handover_to=u))

    def save_model(self, request, obj, form, change):
        """A counsellor who changes the stage of an enquiry that nobody looks after yet takes it on: it is assigned to
        them (decided, as in SD Education). Administrators changing the stage don't take it on, and an enquiry that
        already has a counsellor, or one the form gives to someone, keeps that person. Stage and counsellor changes
        go into the enquiry's history."""
        from . import handover
        events = []
        if change and "status" in form.changed_data:
            events.append(("stage", f"Stage changed to {obj.get_status_display()}."))
        if (change and not request.user.is_superuser and "status" in form.changed_data
                and obj.assigned_to_id is None and "assigned_to" not in form.changed_data):
            # Taken in one step, so two counsellors changing it at the same moment can't both get it.
            if not Enquiry.objects.filter(pk=obj.pk, assigned_to__isnull=True).update(assigned_to=request.user):
                from django.contrib import messages
                self.message_user(request, f"{obj.full_name} has just been taken by another counsellor; your change "
                                  "was not saved.", messages.ERROR)
                return
            airtable.queue(obj.pk)  # a bulk .update() is not seen by the save hook
            obj.assigned_to = request.user
            events.append(("assigned", f"{handover.person_name(request.user)} took on this enquiry."))
            self.message_user(request, "This enquiry is now assigned to you.")
        for name, label in (("email", "Email"), ("phone", "Mobile number")):
            if change and name in form.changed_data:
                old = form.initial.get(name) or "nothing"
                events.append(("contact", f"{label} corrected from {old} to {getattr(obj, name) or 'nothing'}."))
        if change and "assigned_to" in form.changed_data:
            events.append(("assigned", f"Counsellor changed to {handover.person_name(obj.assigned_to)}."))
            obj.handover_to, obj.handover_note = None, ""  # a waiting offer ends when the counsellor is chosen
        super().save_model(request, obj, form, change)
        for kind, text in events:
            handover.record(obj, request.user, kind, text)

    def get_urls(self):
        from django.urls import path
        return [path("<path:object_id>/handover/", self.admin_site.admin_view(self.handover_view),
                     name="core_enquiry_handover"),
                path("<path:object_id>/documents/<int:doc_id>/", self.admin_site.admin_view(self.document_download),
                     name="core_enquiry_document"),
                path("<path:object_id>/documents/", self.admin_site.admin_view(self.documents_view),
                     name="core_enquiry_documents")] + super().get_urls()

    def documents_view(self, request, object_id):
        """POST only: upload a document (staff who can change the enquiry), or delete one (administrators only)."""
        from django.contrib import messages
        from django.core.exceptions import PermissionDenied, ValidationError
        from django.http import HttpResponseNotAllowed
        from django.shortcuts import get_object_or_404, redirect

        from . import handover
        from .models import validate_document
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        e = get_object_or_404(self.get_queryset(request), pk=object_id)
        if not self.has_change_permission(request, e):
            raise PermissionDenied
        back = redirect(reverse("admin:core_enquiry_change", args=[e.pk]) + "#documents")
        if request.POST.get("delete"):
            if not request.user.is_superuser:
                raise PermissionDenied
            doc = get_object_or_404(Document, pk=request.POST["delete"], enquiry=e)
            handover.record(e, request.user, "document", f"Document deleted: {doc.original_name} ({doc.get_kind_display()}).")
            doc.delete()
            messages.success(request, "Document deleted.")
            return back
        f = request.FILES.get("doc_file")
        if not f:
            messages.error(request, "Choose a file to upload.")
            return back
        try:
            validate_document(f)
        except ValidationError as err:
            messages.error(request, " ".join(err.messages))
            return back
        kind = request.POST.get("doc_kind", "other")
        if kind not in dict(Document.KINDS):
            kind = "other"
        name = os.path.basename(f.name)[:200] or "document"
        doc = Document.objects.create(enquiry=e, file=f, original_name=name, kind=kind, size=f.size, uploaded_by=request.user)
        handover.record(e, request.user, "document", f"Document uploaded: {doc.original_name} ({doc.get_kind_display()}).")
        messages.success(request, f"Uploaded {doc.original_name}.")
        return back

    def document_download(self, request, object_id, doc_id):
        """A document, as a download, for staff who can open the enquiry. Never cached, never shown inline."""
        from django.core.exceptions import PermissionDenied
        from django.http import FileResponse, Http404
        from django.shortcuts import get_object_or_404

        get_object_or_404(self.get_queryset(request), pk=object_id)  # counsellors: only enquiries they can see
        doc = get_object_or_404(Document.objects.select_related("enquiry"), pk=doc_id, enquiry_id=object_id)
        if not self.has_view_permission(request, doc.enquiry):
            raise PermissionDenied
        try:
            resp = FileResponse(doc.file.open("rb"), as_attachment=True, filename=doc.original_name)
        except OSError:
            raise Http404
        resp["Cache-Control"] = "private, no-store"
        resp["X-Content-Type-Options"] = "nosniff"
        return resp

    def handover_view(self, request, object_id):
        """POST only: take (an enquiry nobody looks after), offer / withdraw (its counsellor or an administrator),
        accept / decline (the counsellor it was offered to)."""
        from django.contrib import messages
        from django.core.exceptions import PermissionDenied
        from django.http import HttpResponseNotAllowed
        from django.shortcuts import get_object_or_404, redirect

        from . import handover
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        e = get_object_or_404(self.get_queryset(request), pk=object_id)
        if not self.has_change_permission(request, e):
            raise PermissionDenied
        user, action, me = request.user, request.POST.get("action"), handover.person_name(request.user)
        back = redirect("admin:core_enquiry_change", e.pk)
        if action == "take":
            if e.assigned_to_id or not Enquiry.objects.filter(pk=e.pk, assigned_to__isnull=True).update(assigned_to=user):
                messages.error(request, "This enquiry already has a counsellor.")
                return back
            airtable.queue(e.pk)  # a bulk .update() is not seen by the save hook
            e.assigned_to = user
            if e.handover_to_id == user.pk:
                e.handover_to, e.handover_note = None, ""
            e.save(update_fields=["assigned_to", "handover_to", "handover_note", "updated_at"])
            handover.record(e, user, "assigned", f"{me} took on this enquiry.")
            messages.success(request, "This enquiry is now assigned to you.")
        elif action == "offer":
            if not e.assigned_to_id or not handover.can_manage(user, e):
                raise PermissionDenied
            people = {str(u.pk): u for u in handover.counsellors() if u.pk != e.assigned_to_id}
            target = people.get(request.POST.get("ho_to", ""))
            if not target:
                messages.error(request, "Choose the counsellor to hand this enquiry over to.")
                return back
            e.handover_to, e.handover_note = target, request.POST.get("ho_note", "").strip()[:300]
            e.save(update_fields=["handover_to", "handover_note", "updated_at"])
            handover.record(e, user, "handover", f"{me} offered this enquiry to {handover.person_name(target)}"
                            + (f": {e.handover_note}" if e.handover_note else "."))
            handover.notify(target, e, f"Hand-over: {e.full_name}",
                            f"{me} would like you to look after this student" + (f": {e.handover_note}" if e.handover_note else ".")
                            + " Open the enquiry to accept or decline.", request)
            messages.success(request, f"Offered to {handover.person_name(target)}. It stays yours until they accept.")
        elif action in ("accept", "decline"):
            if e.handover_to_id != user.pk:
                messages.error(request, "This hand-over is no longer waiting for you.")
                return back
            previous = e.assigned_to
            if action == "accept":
                e.assigned_to = user
                handover.record(e, user, "assigned", f"{me} accepted the hand-over from {handover.person_name(previous)}.")
                messages.success(request, f"{e.full_name} is now yours.")
            else:
                handover.record(e, user, "handover", f"{me} declined the hand-over.")
                messages.success(request, "Hand-over declined. It stays with its counsellor.")
            e.handover_to, e.handover_note = None, ""
            e.save(update_fields=["assigned_to", "handover_to", "handover_note", "updated_at"])
            if previous and previous.pk != user.pk:
                handover.notify(previous, e, f"Hand-over {'accepted' if action == 'accept' else 'declined'}: {e.full_name}",
                                f"{me} {'accepted' if action == 'accept' else 'declined'} the hand-over.", request)
        elif action == "move":
            # Administrators only (decided): move it straight away, without the counsellor accepting, e.g. when its
            # counsellor is on leave. Not to themselves (administrators don't take enquiries); recorded and emailed.
            if not user.is_superuser or not e.assigned_to_id:
                raise PermissionDenied
            people = {str(u.pk): u for u in handover.counsellors() if u.pk not in (e.assigned_to_id, user.pk)}
            target = people.get(request.POST.get("ho_to", ""))
            if not target:
                messages.error(request, "Choose the counsellor to move this enquiry to.")
                return back
            previous, note = e.assigned_to, request.POST.get("ho_note", "").strip()[:300]
            e.assigned_to, e.handover_to, e.handover_note = target, None, ""
            e.save(update_fields=["assigned_to", "handover_to", "handover_note", "updated_at"])
            handover.record(e, user, "assigned", f"{me} moved this enquiry from {handover.person_name(previous)} to "
                            f"{handover.person_name(target)}" + (f": {note}" if note else "."))
            handover.notify(target, e, f"New student for you: {e.full_name}",
                            f"{me} has moved this student to you" + (f": {note}" if note else "."), request)
            handover.notify(previous, e, f"Moved to {handover.person_name(target)}: {e.full_name}",
                            f"{me} has moved this student to {handover.person_name(target)}"
                            + (f": {note}" if note else "."), request)
            messages.success(request, f"Moved to {handover.person_name(target)}.")
        elif action == "withdraw":
            if not e.handover_to_id or not handover.can_manage(user, e):
                raise PermissionDenied
            handover.record(e, user, "handover", f"{me} withdrew the offer to {handover.person_name(e.handover_to)}.")
            e.handover_to, e.handover_note = None, ""
            e.save(update_fields=["handover_to", "handover_note", "updated_at"])
            messages.success(request, "Offer withdrawn.")
        else:
            messages.error(request, "Unknown action.")
        return back

    def change_view(self, request, object_id, form_url="", extra_context=None):
        from . import handover
        e = self.get_object(request, object_id)
        if e is not None:
            extra_context = {**(extra_context or {}),
                             "can_handover": bool(e.assigned_to_id) and handover.can_manage(request.user, e),
                             "can_take": not e.assigned_to_id,
                             "offered_to_me": e.handover_to_id == request.user.pk,
                             "ho_people": [u for u in handover.counsellors() if u.pk != e.assigned_to_id
                                           and not (request.user.is_superuser and u.pk == request.user.pk)],
                             "ho_missing": handover.without_enquiry_access() if request.user.is_superuser else [],
                             "events": handover.history(e),
                             "ho_url": reverse("admin:core_enquiry_handover", args=[e.pk]),
                             "docs": e.documents.select_related("uploaded_by"),
                             "docs_url": reverse("admin:core_enquiry_documents", args=[e.pk]),
                             "doc_kinds": Document.KINDS,
                             # Administrators see whether its Airtable copy is up to date
                             "airtable_line": request.user.is_superuser
                             and (airtable.is_configured() or e.airtable_status != Enquiry.SyncStatus.OFF)}
        return super().change_view(request, object_id, form_url, extra_context)

    def has_add_permission(self, request):
        return False  # enquiries come from the website form

    def has_delete_permission(self, request, obj=None):
        # Nobody deletes enquiries in the admin, administrators included (decided: no Delete button or action, so none is
        # deleted by accident; if one really must go, it is removed from the database directly).
        return False

    def get_actions(self, request):
        """No "Delete selected" on the list (nobody deletes enquiries in the admin). The only action, "Send ... to Airtable again", is for administrators once
        Airtable is in use; with no action there is no "Action: ... Go" bar or tick boxes (counsellors never have it)."""
        if not request.user.is_superuser or not (
                airtable.is_configured() or Enquiry.objects.exclude(airtable_status=Enquiry.SyncStatus.OFF).exists()):
            return {}
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    def get_list_display(self, request):
        # Administrators' All tab has no Status column (decided); the other tabs keep it, with its Stage box.
        from .list_filters import _params
        if request.user.is_superuser and not _params(request):
            return tuple(f for f in self.list_display if f != "status")
        return self.list_display

    def get_changelist_instance(self, request):
        cl = super().get_changelist_instance(request)
        if "status" not in cl.list_display:
            cl.list_editable = ()  # no Stage box, so no Save button either
        return cl

    def get_list_filter(self, request):
        # Administrators can list the enquiries whose Airtable copy failed (the dashboard card links here).
        if request.user.is_superuser and (airtable.is_configured()
                                          or Enquiry.objects.exclude(airtable_status=Enquiry.SyncStatus.OFF).exists()):
            return (*self.list_filter, "airtable_status")
        return self.list_filter

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "assigned_to":
            from django.contrib.auth import get_user_model
            kwargs["queryset"] = get_user_model().objects.filter(is_staff=True, is_active=True)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class PartOfFilter(admin.SimpleListFilter):
    """"Part of": a university (its colleges), or "Not part of a university"."""
    title, parameter_name = "Part of", "part_of"

    def lookups(self, request, model_admin):
        unis = Institution.objects.filter(parent__isnull=True, colleges__isnull=False).distinct().order_by("name")
        return [(str(u.pk), u.label) for u in unis] + [("none", "Not part of a university")]

    def queryset(self, request, qs):
        v = self.value()
        if v == "none":
            return qs.filter(parent__isnull=True)
        return qs.filter(parent_id=v) if v and v.isdigit() else qs


class InstitutionForm(forms.ModelForm):
    """The college page in the admin: plain boxes (no "Currently/Change" or add/edit icons), examples as placeholders."""

    class Meta:
        model = Institution
        fields = ("name", "short_name", "website_url", "description", "parent", "town", "district",
                  "logo", "colour", "photo", "show_on_website", "sort_order", "intakes")
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "For example College of Science and Technology"}),
            "short_name": forms.TextInput(attrs={"placeholder": "For example CST"}),
            "website_url": forms.URLInput(attrs={"placeholder": "https://www.example.edu.bt"}),
            "description": forms.Textarea(attrs={"rows": 3, "placeholder": "One or two sentences about the college"}),
            "town": forms.TextInput(attrs={"placeholder": "For example Phuentsholing"}),
            "district": forms.TextInput(attrs={"placeholder": "For example Chukha"}),
            "logo": forms.ClearableFileInput(attrs={"accept": ".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"}),
            "colour": forms.TextInput(attrs={"type": "color"}),
            "sort_order": forms.NumberInput(attrs={"min": 0}),
            "show_on_website": forms.CheckboxInput(attrs={"class": "sd-native"}),
            "intakes": forms.Textarea(attrs={"rows": 2, "placeholder": "One per line, for example: Jul (add | open while applications are open)"}),
        }

    # "What you can study here" (layout A, decided): a tick per study area and level, saved as Offering rows.
    offers = forms.MultipleChoiceField(
        required=False, widget=forms.CheckboxSelectMultiple,
        choices=[(f"{f}|{lv}", f"{f}, {label}") for f, _ in FIELDS for lv, label in LEVELS])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # "Part of": only universities (institutions that aren't part of another), never itself.
        parents = Institution.objects.filter(parent__isnull=True)
        if self.instance.pk:
            parents = parents.exclude(pk=self.instance.pk)
        self.fields["parent"].queryset = parents
        self.fields["parent"].empty_label = "Not part of a university"
        self.fields["logo"].error_messages["invalid_image"] = "This file is damaged or not a picture (use PNG, JPG or WebP)."
        widget = self.fields["parent"].widget
        self.fields["parent"].widget = getattr(widget, "widget", widget)  # no edit/add/delete/view icons
        for name in ("name", "short_name", "website_url", "description", "town", "district", "colour",
                     "parent", "logo", "sort_order", "intakes"):
            self.fields[name].help_text = ""
        if self.instance.pk:
            self.initial["offers"] = [f"{o.field}|{o.level}" for o in self.instance.offerings.all()]

    def offer_grid(self):
        """Rows for the tick table: [(study area, [(value, ticked, level label), ...]), ...]."""
        chosen = set(self.data.getlist("offers") if self.is_bound else self.initial.get("offers", []))
        return [(f, [(f"{f}|{lv}", f"{f}|{lv}" in chosen, label) for lv, label in LEVELS]) for f, _ in FIELDS]

    def save_offers(self, inst):
        wanted = {tuple(v.split("|", 1)) for v in self.cleaned_data.get("offers", [])}
        have = {(o.field, o.level): o for o in inst.offerings.all()}
        for key, o in have.items():
            if key not in wanted:
                o.delete()
        Offering.objects.bulk_create([Offering(institution=inst, field=f, level=lv) for f, lv in wanted - set(have)])

    def clean_colour(self):
        return (self.cleaned_data.get("colour") or "").upper()


@admin.register(Institution)
class InstitutionAdmin(FilterBarMixin, admin.ModelAdmin):
    """Cards page (`admin/core/institution/change_form.html`): Institution, Where it is, Logo, What you can study here, side panel.
    The list has SD Education's tabs + filter bar and the Add button top right (`admin_lists.FilterBarMixin`)."""
    form = InstitutionForm
    change_form_template = "admin/core/institution/change_form.html"
    actions = None  # no "Action: ... Go" row, tick boxes or "Delete selected" on the list (decided)
    list_display = ("name", "short_name", "parent", "town", "area_count", "show_on_website", "sort_order")
    list_filter = (PartOfFilter,)
    list_tabs = (("All", {}, ""), ("Shown", {"show_on_website__exact": "1"}, ""),
                 ("Hidden", {"show_on_website__exact": "0"}, "warn"))
    primary_filters = ("part_of",)
    list_title = "Colleges"
    list_subtitle = "Universities and colleges on the website"
    search_placeholder = "Search name, short name or town…"
    add_label = "Add college"
    list_editable = ("show_on_website", "sort_order")
    search_fields = ("name", "short_name", "town", "district")

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("parent").annotate(
            n=Count("offerings__field", distinct=True))

    @admin.display(description="Study areas", ordering="n")
    def area_count(self, obj):
        return obj.n

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        context["level_labels"] = [label for _, label in LEVELS]
        return super().render_change_form(request, context, add, change, form_url, obj)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        if hasattr(form, "save_offers"):
            form.save_offers(form.instance)


@admin.register(Faq)
class FaqAdmin(FilterBarMixin, admin.ModelAdmin):
    fields = ("category", "question", "answer", "sort_order", "is_active")
    list_display = ("question", "category", "sort_order", "is_active")
    list_filter = ("category",)
    primary_filters = ("category",)
    list_editable = ("sort_order", "is_active")
    search_fields = ("question", "answer")
    list_tabs = (("All", {}, ""), ("Shown", {"is_active__exact": "1"}, ""), ("Hidden", {"is_active__exact": "0"}, ""))
    list_title = "FAQs"
    list_subtitle = "Questions and answers on the website"
    search_placeholder = "Search questions and answers…"
    add_label = "Add FAQ"


class HomeSlideForm(forms.ModelForm):
    """A home page slide: what it shows (a college or a promotion), its photo, small label and headline. The College box
    is declared here, so the admin adds no add/edit icons beside it."""
    institution = forms.ModelChoiceField(queryset=Institution.objects.none(), required=False, label="College",
                                         empty_label="Choose a college")

    class Meta:
        model = HomeSlide
        fields = ("kind", "institution", "label", "headline", "photo", "video", "show_text", "is_active", "sort_order")
        widgets = {
            "kind": forms.RadioSelect(attrs={"class": "sd-native"}),
            "label": forms.TextInput(attrs={"placeholder": "For example Applications open"}),
            "headline": forms.TextInput(attrs={"placeholder": "For example Engineering and IT in the foothills"}),
            "photo": forms.ClearableFileInput(attrs={"accept": ".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"}),
            "video": forms.ClearableFileInput(attrs={"accept": ".mp4,.webm,video/mp4,video/webm"}),
            "sort_order": forms.NumberInput(attrs={"min": 0}),
            "is_active": forms.CheckboxInput(attrs={"class": "sd-native"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["institution"].queryset = Institution.objects.filter(parent__isnull=False).order_by("sort_order", "name")
        self.fields["photo"].help_text = ""


class HomePhotoForm(forms.ModelForm):
    class Meta:
        model = HomePhoto
        fields = ("photo",)
        widgets = {"photo": forms.ClearableFileInput(attrs={"accept": ".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"})}


@admin.register(HomeSlide)
class HomeSlideAdmin(FilterBarMixin, admin.ModelAdmin):
    """Home page slideshow (design B): cards page `admin/core/homeslide/change_form.html` with a live preview of the slide;
    list with a small photo, the slide, what it shows, order and Show on website."""
    form = HomeSlideForm
    change_form_template = "admin/core/homeslide/change_form.html"
    list_display = ("thumb", "heading_cell", "kind", "media_cell", "size_cell", "sort_order", "is_active")
    change_list_template = "admin/core/homeslide/change_list.html"
    list_display_links = ("heading_cell",)
    list_editable = ("sort_order", "is_active")
    search_fields = ("headline", "label", "institution__name")
    list_tabs = (("All", {}, ""), ("Shown", {"is_active__exact": "1"}, ""), ("Hidden", {"is_active__exact": "0"}, ""))
    list_title = "Home page slides"
    list_subtitle = "The photos that change by themselves at the top of the home page, after its own photo"
    search_placeholder = "Search slides…"
    add_label = "Add slide"
    actions = None

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("institution")

    @admin.display(description="Photo")
    def thumb(self, obj):
        return format_html('<img class="hsl-thumb" src="{}" alt="">', obj.photo_url) if obj.photo else "-"

    @admin.display(description="Photo size")
    def size_cell(self, obj):
        from .models import photo_size
        size = photo_size(obj.photo)
        if not size:
            return format_html('<span class="sd-dash">-</span>')
        ok = size[0] >= 1920 and size[1] >= 1080
        return format_html('<span class="sd-pill sd-pill--{}" title="{}">{} × {}</span>', "ok" if ok else "warn",
                           "Sharp on large screens" if ok else "Smaller than 1920 × 1080: looks soft on large screens", *size)

    def changelist_view(self, request, extra_context=None):
        from .models import photo_size
        hp = HomePhoto.current()
        size = photo_size(hp.photo) if hp else None
        extra = {"home_photo": hp, "home_photo_size": size or (1536, 1024),
                 "home_photo_ok": bool(size and size[0] >= 1920 and size[1] >= 1080),
                 "can_change_first": self.has_change_permission(request)}
        return super().changelist_view(request, {**(extra_context or {}), **extra})

    def get_urls(self):
        from django.urls import path
        return [path("first-slide/", self.admin_site.admin_view(self.first_slide_view), name="core_homeslide_first")] + super().get_urls()

    def first_slide_view(self, request):
        """The first slide's photo (`HomePhoto`): one card, Choose photo, Remove the photo, Save."""
        from django.contrib import messages
        from django.core.exceptions import PermissionDenied
        from django.shortcuts import redirect
        from django.template.response import TemplateResponse
        if not self.has_change_permission(request):
            raise PermissionDenied
        hp = HomePhoto.current() or HomePhoto.objects.create()
        form = HomePhotoForm(request.POST or None, request.FILES or None, instance=hp)
        if request.method == "POST" and form.is_valid():
            form.save()
            messages.success(request, "Saved. The first slide uses this photo." if hp.photo else "Saved. The first slide uses the built-in campus photo.")
            return redirect("admin:core_homeslide_changelist")
        from .models import photo_size
        return TemplateResponse(request, "admin/core/homeslide/first_slide.html", {
            **self.admin_site.each_context(request), "title": "First slide photo", "form": form, "hp": hp,
            "size": photo_size(hp.photo), "opts": self.model._meta})

    @admin.display(description="Plays")
    def media_cell(self, obj):
        return format_html('<span class="sd-pill sd-pill--ok">{}</span>', "Video" if obj.video else "Photo")

    @admin.display(description="Slide", ordering="headline")
    def heading_cell(self, obj):
        return obj.heading


class CostItemForm(forms.ModelForm):
    """Living cost page: amounts in Nu. (converted on the website), examples as placeholders, no help lines."""

    class Meta:
        model = CostItem
        fields = ("item", "nu_from", "nu_to", "sort_order")
        widgets = {
            "item": forms.TextInput(attrs={"placeholder": "For example Hostel room on campus", "data-cost-item": ""}),
            "nu_from": forms.NumberInput(attrs={"placeholder": "For example 5000", "min": 0, "step": 1, "data-cost-from": ""}),
            "nu_to": forms.NumberInput(attrs={"placeholder": "For example 10000", "min": 0, "step": 1, "data-cost-to": ""}),
            "sort_order": forms.NumberInput(attrs={"min": 0}),
        }
        labels = {"nu_from": "From", "nu_to": "To"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            f.help_text = ""


class MenuLinkForm(forms.ModelForm):
    """A link in the top menu's Programme dropdown: text and address, examples as placeholders, no help lines."""

    class Meta:
        model = MenuLink
        fields = ("title", "url", "is_active", "sort_order")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "For example DGI Summer Programme"}),
            "url": forms.TextInput(attrs={"placeholder": "For example https://summerprogramme.dgi.edu.bt/", "inputmode": "url"}),
            "sort_order": forms.NumberInput(attrs={"min": 0}),
        }
        help_texts = {"url": ""}


@admin.register(MenuLink)
class MenuLinkAdmin(FilterBarMixin, admin.ModelAdmin):
    """The top menu's "Programme" dropdown (decided December 2026): one row per link, cards page
    `admin/core/menulink/change_form.html` (Link text, Link address; side panel Show on website, Order in lists, Save)."""
    form = MenuLinkForm
    change_form_template = "admin/core/menulink/change_form.html"
    list_display = ("title", "url", "sort_order", "is_active")
    list_editable = ("sort_order", "is_active")
    search_fields = ("title", "url")
    list_tabs = (("All", {}, ""), ("Shown", {"is_active__exact": "1"}, ""), ("Hidden", {"is_active__exact": "0"}, ""))
    list_title = "Programme menu"
    list_subtitle = "Links in the top menu's Programme dropdown"
    search_placeholder = "Search links…"
    add_label = "Add link"


class InfoPageForm(forms.ModelForm):
    """An information page: section, title, page address (filled from the title when empty), summary, text."""

    class Meta:
        model = InfoPage
        fields = ("section", "title", "slug", "summary", "body", "is_active", "sort_order")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "For example Scholarships"}),
            "slug": forms.TextInput(attrs={"placeholder": "Filled in from the title"}),
            "summary": forms.TextInput(attrs={"placeholder": "One short line, shown on cards and in the menu"}),
            "body": forms.Textarea(attrs={"rows": 18, "class": "ip-body",
                                          "placeholder": "Write the page here. Leave a blank line between paragraphs."}),
            "sort_order": forms.NumberInput(attrs={"min": 0}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slug"].required = False
        for f in self.fields.values():
            f.help_text = ""


@admin.register(InfoPage)
class InfoPageAdmin(FilterBarMixin, admin.ModelAdmin):
    """Information pages in the gateway sections (design option A, December 2026): card page
    `admin/core/infopage/change_form.html` ("Page": Menu section, Title, Page address, Short summary; "Text" with a
    formatting guide; side panel Show on website, Order in lists, Save, See it on the website, All pages, Delete)."""
    form = InfoPageForm
    change_form_template = "admin/core/infopage/change_form.html"
    list_display = ("title", "section", "written", "sort_order", "is_active")
    list_editable = ("sort_order", "is_active")
    list_filter = ("section",)
    primary_filters = ("section",)
    ordering = ("sort_order", "title")  # the drafts were numbered in menu order
    actions = None  # no "Action: ... Go" row or tick boxes (as on Colleges); delete from the page itself
    search_fields = ("title", "summary", "body")
    list_tabs = (("All", {}, ""), ("Shown", {"is_active__exact": "1"}, ""), ("Hidden", {"is_active__exact": "0"}, ""))
    list_title = "Information pages"
    list_subtitle = "Pages under the top menu's sections, e.g. Scholarships or Accommodation"
    search_placeholder = "Search pages…"
    add_label = "Add page"

    @admin.display(description="Text", ordering="body")
    def written(self, obj):
        return format_html('<span class="sd-pill sd-pill--ok">{}</span>', "Written") if obj.body.strip() else \
            format_html('<span class="sd-pill sd-pill--warn">{}</span>', "Not written yet")


class NewsItemForm(forms.ModelForm):
    class Meta:
        model = NewsItem
        fields = ("kind", "title", "summary", "published_on", "starts_on", "ends_on", "place", "body", "link_url",
                  "photo", "is_active")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "For example Applications open for July intake"}),
            "summary": forms.TextInput(attrs={"placeholder": "One line, shown on cards"}),
            "published_on": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "starts_on": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "ends_on": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "place": forms.TextInput(attrs={"placeholder": "For example Thimphu, or Online"}),
            "body": forms.Textarea(attrs={"rows": 12, "class": "ip-body"}),
            "link_url": forms.URLInput(attrs={"placeholder": "Optional: https://..."}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            f.help_text = ""


@admin.register(NewsItem)
class NewsItemAdmin(FilterBarMixin, admin.ModelAdmin):
    """News & events (gateway stage 5, December 2026): card page `admin/core/newsitem/change_form.html`."""
    form = NewsItemForm
    change_form_template = "admin/core/newsitem/change_form.html"
    list_display = ("title", "kind", "published_on", "starts_on", "is_active")
    list_editable = ("is_active",)
    list_filter = ("kind",)
    primary_filters = ("kind",)
    search_fields = ("title", "summary", "body", "place")
    list_tabs = (("All", {}, ""), ("News", {"kind__exact": "news"}, ""), ("Events", {"kind__exact": "event"}, ""),
                 ("Hidden", {"is_active__exact": "0"}, ""))
    list_title = "News & events"
    list_subtitle = "News and events on the website"
    search_placeholder = "Search news and events…"
    add_label = "Add news or event"
    actions = None


class StudentStoryForm(forms.ModelForm):
    class Meta:
        model = StudentStory
        fields = ("name", "home", "institution", "studies", "quote", "body", "photo", "consent", "is_active", "sort_order")
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "For example Priya"}),
            "home": forms.TextInput(attrs={"placeholder": "For example India, or Paro"}),
            "studies": forms.TextInput(attrs={"placeholder": "For example Engineering & IT"}),
            "quote": forms.TextInput(attrs={"placeholder": "One or two sentences in their words"}),
            "body": forms.Textarea(attrs={"rows": 12, "class": "ip-body"}),
            "sort_order": forms.NumberInput(attrs={"min": 0}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["institution"].empty_label = "Not given"
        self.fields["institution"].widget.can_add_related = False
        for f in self.fields.values():
            f.help_text = ""


@admin.register(StudentStory)
class StudentStoryAdmin(FilterBarMixin, admin.ModelAdmin):
    """Student stories (gateway stage 5, December 2026): shown only with the student's agreement. Card page
    `admin/core/studentstory/change_form.html`."""
    form = StudentStoryForm
    change_form_template = "admin/core/studentstory/change_form.html"
    list_display = ("name", "home", "institution", "consent", "sort_order", "is_active")
    list_editable = ("sort_order", "is_active")
    search_fields = ("name", "home", "studies", "quote")
    list_tabs = (("All", {}, ""), ("Shown", {"is_active__exact": "1"}, ""), ("Hidden", {"is_active__exact": "0"}, ""))
    list_title = "Student stories"
    list_subtitle = "Stories students agreed to share"
    search_placeholder = "Search stories…"
    add_label = "Add story"
    actions = None


@admin.register(CostItem)
class CostItemAdmin(FilterBarMixin, admin.ModelAdmin):
    """Cards page (`admin/core/costitem/change_form.html`): Living cost (Item; From and To after "Nu.") with a preview of
    its row in "Rough monthly costs" in every currency the website offers, at today's rates (`core/currency.py`);
    side panel Order in lists, Save, All living costs, Delete."""
    form = CostItemForm
    change_form_template = "admin/core/costitem/change_form.html"
    list_display = ("item", "nu_cell", "usd_cell", "sort_order")
    list_editable = ("sort_order",)
    search_fields = ("item",)
    list_title = "Living costs"
    list_subtitle = "Monthly costs shown on the website, in Nu. (converted for visitors)"
    search_placeholder = "Search items…"
    add_label = "Add living cost"

    @admin.display(description="Per month (Nu.)", ordering="nu_from")
    def nu_cell(self, obj):
        return obj.amounts.get("BTN", "")

    @admin.display(description="About (US$)")
    def usd_cell(self, obj):
        return obj.amounts.get("USD") or "-"

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        from . import currency
        rates, when = currency.current_rates()
        context["cur_rates"] = [{"code": c, "symbol": sym, "name": name, "rate": rates[c]}
                                for c, sym, name in currency.options(rates)]
        context["cur_when"] = when
        return super().render_change_form(request, context, add, change, form_url, obj)


class HomeVideoForm(forms.ModelForm):
    """Home page video: plain boxes, examples as placeholders, no help lines."""

    class Meta:
        model = HomeVideo
        fields = ("source", "video_file", "facebook_url", "youtube_url", "title", "courtesy", "channel_url", "show_on_website")
        widgets = {
            "source": forms.RadioSelect,
            "facebook_url": forms.URLInput(attrs={"placeholder": "https://www.facebook.com/<page>/videos/1234567890"}),
            "youtube_url": forms.URLInput(attrs={"placeholder": "https://www.youtube.com/watch?v=... or https://youtu.be/..."}),
            "title": forms.TextInput(attrs={"placeholder": "For example See student life in Bhutan"}),
            "courtesy": forms.TextInput(attrs={"placeholder": "For example Samtse College of Education"}),
            "channel_url": forms.URLInput(attrs={"placeholder": "Optional: https://www.youtube.com/@channelname"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            f.help_text = ""


@admin.register(HomeVideo)
class HomeVideoAdmin(admin.ModelAdmin):
    """One row (migration 0008): the sidebar opens it straight away. Cards page
    (`admin/core/homevideo/change_form.html`): "Video" (Play from, video file or Facebook link, title only), side panel
    Show on website, Save, See it on the website, then "Cover picture" (16:9 preview, Choose picture, Remove)."""
    form = HomeVideoForm
    change_form_template = "admin/core/homevideo/change_form.html"

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        from django.shortcuts import redirect
        obj = HomeVideo.objects.first() or HomeVideo.objects.create()
        return redirect("admin:core_homevideo_change", obj.pk)

    def response_change(self, request, obj):
        from django.contrib import messages
        from django.shortcuts import redirect
        if obj.show_on_website:
            messages.success(request, "Saved. The video is on the home page.")
        else:
            messages.success(request, "Saved. The video is not shown on the website (switch on Show on website).")
        return redirect("admin:core_homevideo_change", obj.pk)


class IntlPhotoForm(forms.ModelForm):
    class Meta:
        model = IntlPhoto
        fields = ("photo", "alt")
        widgets = {"photo": forms.ClearableFileInput(attrs={"accept": ".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"}),
                   "alt": forms.TextInput(attrs={"placeholder": "For example Students outside a college in Bhutan"})}


@admin.register(IntlPhoto)
class IntlPhotoAdmin(admin.ModelAdmin):
    """One row: the sidebar opens it straight away. Card page `admin/core/intlphoto/change_form.html`: a preview of the
    International students header (design B), Choose photo, Remove the photo, Describe the photo; side panel Save,
    See it on the website."""
    form = IntlPhotoForm
    change_form_template = "admin/core/intlphoto/change_form.html"

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        from django.shortcuts import redirect
        obj = IntlPhoto.objects.first() or IntlPhoto.objects.create()
        return redirect("admin:core_intlphoto_change", obj.pk)

    def render_change_form(self, request, context, *args, **kwargs):
        from .models import photo_size
        context["photo_size"] = photo_size(context.get("original").photo) if context.get("original") else None
        return super().render_change_form(request, context, *args, **kwargs)

    def response_change(self, request, obj):
        from django.contrib import messages
        from django.shortcuts import redirect
        messages.success(request, "Saved. The International students page shows this photo." if obj.photo
                         else "Saved. The International students page shows the globe (no photo).")
        return redirect("admin:core_intlphoto_change", obj.pk)


class NewsPhotoForm(forms.ModelForm):
    class Meta:
        model = NewsPhoto
        fields = ("photo",)
        widgets = {"photo": forms.ClearableFileInput(attrs={"accept": ".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"})}


@admin.register(NewsPhoto)
class NewsPhotoAdmin(admin.ModelAdmin):
    """One row: the sidebar opens it straight away. Card page `admin/core/newsphoto/change_form.html`: a preview of the
    News & events header, Choose photo, Remove the photo; side panel Save, See it on the website."""
    form = NewsPhotoForm
    change_form_template = "admin/core/newsphoto/change_form.html"

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        from django.shortcuts import redirect
        obj = NewsPhoto.objects.first() or NewsPhoto.objects.create()
        return redirect("admin:core_newsphoto_change", obj.pk)

    def response_change(self, request, obj):
        from django.contrib import messages
        from django.shortcuts import redirect
        messages.success(request, "Saved. The News & events page shows this photo." if obj.photo
                         else "Saved. The News & events page shows the campus photo.")
        return redirect("admin:core_newsphoto_change", obj.pk)


class HomePromoForm(forms.ModelForm):
    class Meta:
        model = HomePromo
        fields = ("show_on_website", "tag", "title", "text", "button", "link", "photo")
        widgets = {"photo": forms.ClearableFileInput(attrs={"accept": ".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"}),
                   "tag": forms.TextInput(attrs={"placeholder": "For example the place, up to 80 characters", "data-promo": "tag"}),
                   "title": forms.TextInput(attrs={"placeholder": "For example the programme's name", "data-promo": "title"}),
                   "text": forms.Textarea(attrs={"rows": 3, "placeholder": "A few words about it (optional, up to 300 characters)", "data-promo": "text"}),
                   "button": forms.TextInput(attrs={"placeholder": "Find out more", "data-promo": "button"}),
                   "link": forms.URLInput(attrs={"placeholder": "https://"})}


@admin.register(HomePromo)
class HomePromoAdmin(admin.ModelAdmin):
    """One row (migration 0026): the sidebar opens it straight away. Card page `admin/core/homepromo/change_form.html`:
    a live preview of the banner, the words, the link and the photo; side panel Show on website, Save, See it on the
    website."""
    form = HomePromoForm
    change_form_template = "admin/core/homepromo/change_form.html"

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        from django.shortcuts import redirect
        obj = HomePromo.objects.first() or HomePromo.objects.create()
        return redirect("admin:core_homepromo_change", obj.pk)

    def render_change_form(self, request, context, *args, **kwargs):
        from .models import photo_size
        context["photo_size"] = photo_size(context.get("original").photo) if context.get("original") else None
        return super().render_change_form(request, context, *args, **kwargs)

    def response_change(self, request, obj):
        from django.contrib import messages
        from django.shortcuts import redirect
        messages.success(request, "Saved. The promotion is on the home page, above the video." if HomePromo.current()
                         else "Saved. The promotion is not shown on the website (switch on Show on website).")
        return redirect("admin:core_homepromo_change", obj.pk)


class StudyAreaPhotoForm(forms.ModelForm):
    class Meta:
        model = StudyAreaPhoto
        fields = ("photo",)


@admin.register(StudyAreaPhoto)
class StudyAreaPhotoAdmin(admin.ModelAdmin):
    """One page for every study area's card photo (`admin/core/studyareaphoto/photos.html`): a card per area with a
    preview of its card, Choose photo and Remove, one Save. The rows are fixed (migration 0019): no add or delete."""

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_urls(self):
        return [u for u in super().get_urls() if u.name and u.name.endswith("_changelist")]

    def changelist_view(self, request, extra_context=None):
        from django.contrib import messages
        from django.core.exceptions import PermissionDenied
        from django.forms import modelformset_factory
        from django.shortcuts import redirect
        from django.template.response import TemplateResponse

        from . import content
        from .models import field_slug
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied
        for field, _ in FIELDS:
            StudyAreaPhoto.objects.get_or_create(field=field)
        order = {f: i for i, (f, _) in enumerate(FIELDS)}
        rows = sorted(StudyAreaPhoto.objects.filter(field__in=order), key=lambda r: order[r.field])
        can_change = self.has_change_permission(request)
        FormSet = modelformset_factory(StudyAreaPhoto, form=StudyAreaPhotoForm, extra=0)
        qs = StudyAreaPhoto.objects.filter(pk__in=[r.pk for r in rows])
        if request.method == "POST":
            if not can_change:
                raise PermissionDenied
            formset = FormSet(request.POST, request.FILES, queryset=qs)
            if formset.is_valid():
                changed = formset.save()
                messages.success(request, "Saved. The photos are on the study area cards." if changed
                                 else "Nothing changed.")
                return redirect("admin:core_studyareaphoto_changelist")
            messages.error(request, "Please correct the photos marked below.")
        else:
            formset = FormSet(queryset=qs)
        forms_by_pk = {f.instance.pk: f for f in formset.forms}
        cards = [{"row": r, "form": forms_by_pk[r.pk], "icon": content.FIELD_ICONS.get(r.field, ""),
                  "colour": "fc%d" % order[r.field], "slug": field_slug(r.field)} for r in rows]
        return TemplateResponse(request, "admin/core/studyareaphoto/photos.html", {
            **self.admin_site.each_context(request), "title": "Study area photos", "opts": self.model._meta,
            "formset": formset, "cards": cards, "can_change": can_change})


@admin.register(AuthenticatorDevice)
class AuthenticatorDeviceAdmin(FilterBarMixin, admin.ModelAdmin):
    """Administrators only. Delete someone's app (lost phone) and they set it up again at their next sign-in."""
    list_display = ("user", "set_up", "confirmed_at")
    list_select_related = ("user",)
    search_fields = ("user__username", "user__first_name", "user__last_name", "user__email")
    list_tabs = (("All", {}, ""), ("Set up", {"confirmed__exact": "1"}, ""), ("Not finished", {"confirmed__exact": "0"}, "warn"))
    list_title = "Authenticator apps"
    list_subtitle = "Delete someone's app (a lost phone) and they set it up again at their next sign-in"
    search_placeholder = "Search name, username or email…"
    readonly_fields = ("user", "confirmed", "confirmed_at", "created_at")
    fields = readonly_fields

    @admin.display(description="Set up")
    def set_up(self, obj):
        return format_html("<b>{}</b>", "Yes" if obj.confirmed else "Not finished")

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


from . import user_admin  # noqa: E402,F401  (the users page, SD Education design)


@admin.register(ReportDownload)
class ReportDownloadAdmin(FilterBarMixin, admin.ModelAdmin):
    """Audit log of report downloads: administrators only, read only."""
    list_display = ("created_at", "username", "report_name", "file_type", "period", "rows", "ip")
    list_filter = ("report", "file_type", "created_at")
    primary_filters = ("report", "file_type")
    filter_titles = {"report": "Report", "file_type": "File type", "created_at": "Downloaded"}
    search_fields = ("username", "ip")
    list_title = "Report downloads"
    list_subtitle = "Every report downloaded from the Reports page"
    search_placeholder = "Search username or address…"
    list_display_links = None

    @admin.display(description="Report", ordering="report")
    def report_name(self, obj):
        from .reports import OLD_NAMES, REPORT_CARDS
        return REPORT_CARDS.get(obj.report, (OLD_NAMES.get(obj.report, obj.report),))[0]

    def has_module_permission(self, request):
        return request.user.is_active and request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_active and request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
