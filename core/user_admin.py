"""Admin users page in SD Education's design: "Their details" (one Full name box), Access cards (Staff,
Administrator, No staff access), "Admin access" (None / View / Edit per area, grouped cards with "Set all"),
"Sign-in" tiles (password with Set a new password / Email a reset link, two-step, last signed in, joined).
Accounts are switched off ("Can sign in"), never deleted, so enquiries keep who handled them."""

import re

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group, Permission
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404, redirect
from django.template.loader import render_to_string
from django.urls import path
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.html import format_html
from django.utils.http import urlsafe_base64_encode
import logging

from .admin_lists import FilterBarMixin

log = logging.getLogger(__name__)
User = get_user_model()

STAFF, ADMIN, NONE = "staff", "admin", "none"
ROLES = [(STAFF, "Staff"), (ADMIN, "Administrator")]
ROLES_WITH_NONE = ROLES + [(NONE, "No staff access")]

NO, VIEW, EDIT = "none", "view", "edit"
ACCESS_CHOICES = [(NO, "None"), (VIEW, "View"), (EDIT, "Edit")]
# Parts of the admin staff can be given (administrators can always open everything). Enquiries can't be added
# in the admin (they come from the website), so Edit there is view + change.
AREAS = [
    ("enquiry", "Enquiries", ("view", "change")),  # only administrators delete enquiries
    ("institution", "Colleges", None),
    ("infopage", "Information pages", None),
    ("newsitem", "News & events", None),
    ("newsphoto", "News & events photo", ("view", "change")),
    ("studentstory", "Student stories", None),
    ("faq", "FAQs", None),
    ("menulink", "Programme menu", None),
    ("costitem", "Living costs", None),
    ("homevideo", "Home page video", ("view", "change")),
    ("studyareaphoto", "Study area photos", ("view", "change")),
    ("homeslide", "Home page slides", None),
    ("intlphoto", "International students photo", ("view", "change")),
    ("homepromo", "Home page promotion", ("view", "change")),
    ("menusetting", "Top menu", ("view", "change")),  # the dashboard's Partner with us switch
]
ACCESS_GROUPS = [
    ("Colleges", ["institution"]),
    ("Website pages", ["infopage", "newsitem", "newsphoto", "studentstory", "faq", "menulink", "costitem", "homeslide", "homevideo", "homepromo", "studyareaphoto", "intlphoto", "menusetting"]),
]


def _codenames(model, edit_actions, level):
    if level == VIEW:
        return {f"view_{model}"}
    if level == EDIT:
        return {f"{a}_{model}" for a in (edit_actions or ("view", "add", "change", "delete"))}
    return set()


def area_level(user, model):
    have = set(user.user_permissions.filter(content_type__app_label="core").values_list("codename", flat=True))
    if f"change_{model}" in have:
        return EDIT
    return VIEW if f"view_{model}" in have else NO


def apply_area_access(user, levels):
    managed, wanted = set(), set()
    for model, _label, edit_actions in AREAS:
        managed |= _codenames(model, None, EDIT)
        wanted |= _codenames(model, edit_actions, levels.get(model, NO))
    current = user.user_permissions.filter(content_type__app_label="core", codename__in=managed)
    user.user_permissions.remove(*[p for p in current if p.codename not in wanted])
    user.user_permissions.add(*Permission.objects.filter(content_type__app_label="core", codename__in=wanted))


def role_of(user):
    return ADMIN if user.is_superuser else STAFF if user.is_staff else NONE


def apply_role(user, role):
    user.is_staff = role in (STAFF, ADMIN)
    user.is_superuser = role == ADMIN


def split_name(full):
    parts = " ".join((full or "").split()).split(" ", 1)
    return parts[0], (parts[1] if len(parts) > 1 else "")


class CardRadio(forms.RadioSelect):
    """Radio buttons shown as cards with a title only."""

    def render(self, name, value, attrs=None, renderer=None):
        disabled = (attrs or {}).get("disabled") or self.attrs.get("disabled")
        return format_html('<div class="ua-cards" role="radiogroup">{}</div>', format_html("".join(
            format_html('<label class="ua-card"><input type="radio" class="sd-native" name="{}" value="{}"{}{}>'
                        '<span>{}</span></label>', name, key, " checked" if str(value) == key else "",
                        " disabled" if disabled else "", title)
            for key, title in self.choices)))


class SegmentRadio(forms.RadioSelect):
    """None / View / Edit as a three-part switch."""

    def render(self, name, value, attrs=None, renderer=None):
        return format_html('<div class="ua-seg" role="radiogroup">{}</div>', format_html("".join(
            format_html('<label><input type="radio" class="sd-native" name="{}" value="{}"{}><span>{}</span></label>',
                        name, key, " checked" if str(value or NO) == key else "", label)
            for key, label in ACCESS_CHOICES)))


def _clean_email(form):
    email = (form.cleaned_data.get("email") or "").strip().lower()
    others = User.objects.filter(email__iexact=email)
    if form.instance.pk:
        others = others.exclude(pk=form.instance.pk)
    if email and others.exists():
        raise forms.ValidationError("Another user already has this email address.")
    return email


class _Common(forms.ModelForm):
    full_name = forms.CharField(label="Full name", max_length=301, required=False,
                                widget=forms.TextInput(attrs={"placeholder": "First and last name", "autocomplete": "off"}))
    email = forms.EmailField(label="Email address", required=False,
                             widget=forms.EmailInput(attrs={"placeholder": "They can sign in with this or their username"}))

    class Meta:
        model = User
        fields = ("username", "email")

    def clean_full_name(self):
        full = " ".join((self.cleaned_data.get("full_name") or "").split())
        first, last = split_name(full)
        if len(first) > 150 or len(last) > 150:
            raise forms.ValidationError("That name is too long.")
        return full

    def clean_email(self):
        return _clean_email(self)

    def _apply(self, user):
        user.first_name, user.last_name = split_name(self.cleaned_data.get("full_name", ""))
        apply_role(user, self.cleaned_data["role"])


class UserAddForm(_Common):
    username = forms.CharField(max_length=150, required=False,
                               widget=forms.TextInput(attrs={"placeholder": "Optional: the start of their email if left empty"}))
    role = forms.ChoiceField(label="Access", choices=ROLES, initial=STAFF, widget=CardRadio)
    password1 = forms.CharField(label="Password", strip=False, widget=forms.PasswordInput(
        attrs={"autocomplete": "new-password", "placeholder": "At least 12 characters"}))
    password2 = forms.CharField(label="Type it again", strip=False,
                                widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["full_name"].required = True
        self.fields["email"].required = True

    def clean_username(self):
        username = (self.cleaned_data.get("username") or "").strip()
        if username:
            if not re.fullmatch(r"[\w.@+-]+", username):
                raise forms.ValidationError("Use letters, numbers and @ . + - _ only.")
            if User.objects.filter(username__iexact=username).exists():
                raise forms.ValidationError("That username is taken.")
        return username

    def clean(self):
        data = super().clean()
        if not data.get("username") and data.get("email"):
            base = re.sub(r"[^\w.+-]", "", data["email"].split("@")[0]).lower()[:140] or "user"
            name, n = base, 2
            while User.objects.filter(username__iexact=name).exists():
                name, n = f"{base}{n}", n + 1
            data["username"] = name
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p1 != p2:
            self.add_error("password2", "The two passwords don't match.")
        elif p1:
            first, last = split_name(data.get("full_name", ""))
            try:
                password_validation.validate_password(p1, User(username=data.get("username", ""),
                                                              email=data.get("email", ""), first_name=first, last_name=last))
            except forms.ValidationError as e:
                self.add_error("password1", e)
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = self.cleaned_data["username"]
        self._apply(user)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class UserEditForm(_Common):
    role = forms.ChoiceField(label="Access", choices=ROLES_WITH_NONE, widget=CardRadio)
    for _model, _label, _edit in AREAS:
        locals()[f"access_{_model}"] = forms.ChoiceField(label=_label, choices=ACCESS_CHOICES, required=False,
                                                         widget=SegmentRadio)
    del _model, _label, _edit

    class Meta(_Common.Meta):
        fields = ("username", "email", "is_active")
        widgets = {"is_active": forms.CheckboxInput(attrs={"class": "sd-native"})}

    def __init__(self, *args, **kwargs):
        self.request_user = kwargs.pop("request_user", None)
        super().__init__(*args, **kwargs)
        self.fields["username"].help_text = ""
        self.fields["full_name"].initial = " ".join(x for x in (self.instance.first_name, self.instance.last_name) if x)
        self.fields["role"].initial = role_of(self.instance)
        for model, *_ in AREAS:
            self.fields[f"access_{model}"].initial = area_level(self.instance, model)
        self.own = bool(self.request_user and self.request_user.pk == self.instance.pk)
        if self.own:  # nobody locks themselves out
            self.fields["role"].disabled = True
            self.fields["is_active"].disabled = True

    def clean(self):
        data = super().clean()
        if self.instance.is_superuser and (data.get("role") != ADMIN or not data.get("is_active")):
            others = User.objects.filter(is_superuser=True, is_active=True).exclude(pk=self.instance.pk)
            if not others.exists():
                raise forms.ValidationError("This is the only active administrator, so it must stay one and keep signing in.")
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        self._apply(user)
        if commit:
            user.save()
        return user

    def access_groups(self):
        return [(title, [self[f"access_{m}"] for m in models]) for title, models in ACCESS_GROUPS]

    def area_levels(self):
        return {model: self.cleaned_data.get(f"access_{model}") or NO for model, *_ in AREAS}


def send_reset_link(request, user):
    """Email a one-time link to choose a password (the same email as "Forgot your password?")."""
    ctx = {"user": user, "uid": urlsafe_base64_encode(force_bytes(user.pk)),
           "token": default_token_generator.make_token(user), "domain": request.get_host(),
           "protocol": "https" if request.is_secure() else "http"}
    subject = " ".join(render_to_string("registration/password_reset_subject.txt", ctx).split())
    send_mail(subject, render_to_string("registration/password_reset_email.txt", ctx),
              settings.DEFAULT_FROM_EMAIL, [user.email])


class AccountFilter(admin.SimpleListFilter):
    title, parameter_name = "account", "account"

    def lookups(self, request, model_admin):
        return [("active", "Active"), ("off", "Switched off")]

    def queryset(self, request, qs):
        return {"active": qs.filter(is_active=True), "off": qs.filter(is_active=False)}.get(self.value(), qs)


class AccessFilter(admin.SimpleListFilter):
    title, parameter_name = "access", "access"

    def lookups(self, request, model_admin):
        return ROLES_WITH_NONE

    def queryset(self, request, qs):
        return {ADMIN: qs.filter(is_superuser=True), STAFF: qs.filter(is_staff=True, is_superuser=False),
                NONE: qs.filter(is_staff=False)}.get(self.value(), qs)


admin.site.unregister(User)
admin.site.unregister(Group)  # access is set per person on their page


@admin.register(User)
class StaffUserAdmin(FilterBarMixin, UserAdmin):
    form = UserEditForm
    add_form = UserAddForm
    change_form_template = "admin/auth/user/change_form.html"
    add_form_template = "admin/auth/user/change_form.html"
    fieldsets = ((None, {"fields": ("full_name", "email", "username", "role", "is_active")
                         + tuple(f"access_{m}" for m, *_ in AREAS)}),)
    add_fieldsets = ((None, {"fields": ("full_name", "email", "username", "role", "password1", "password2")}),)
    list_display = ("name_cell", "email", "role_badge", "status_badge", "two_step_cell", "last_seen")
    list_display_links = ("name_cell",)
    list_filter = (AccountFilter, AccessFilter)
    list_tabs = (("All", {}, ""), ("Active", {"account": "active"}, ""), ("Switched off", {"account": "off"}, "warn"),
                 ("Administrators", {"access": ADMIN}, ""), ("Staff", {"access": STAFF}, ""))
    primary_filters = ("account", "access")
    filter_titles = {"account": "Account", "access": "Access"}
    list_title = "Users"
    list_subtitle = "Everyone who can sign in to this admin"
    search_placeholder = "Search name, username or email…"
    add_label = "Add user"
    list_select_related = ("authenticator",)
    search_fields = ("username", "first_name", "last_name", "email")
    ordering = ("first_name", "last_name", "username")
    filter_horizontal = ()

    @admin.display(description="Name", ordering="first_name")
    def name_cell(self, obj):
        """Initials in a round badge, the name, and the username under it (like SD Education's users list)."""
        name = obj.get_full_name() or obj.username
        initials = "".join(w[0] for w in name.split()[:2]).upper() or "?"
        return format_html('<span class="sd-person"><i>{}</i><span><b>{}</b><small>{}</small></span></span>',
                           initials, name, obj.username)

    @admin.display(description="Access", ordering="is_superuser")
    def role_badge(self, obj):
        label = dict(ROLES_WITH_NONE)[role_of(obj)]
        return format_html('<span class="ua-badge{}">{}</span>', " is-admin" if obj.is_superuser else "", label)

    @admin.display(description="Account", ordering="is_active")
    def status_badge(self, obj):
        return format_html('<span class="ua-badge {}">{}</span>', "is-on" if obj.is_active else "is-off",
                           "Active" if obj.is_active else "Switched off")

    @admin.display(description="Two-step")
    def two_step_cell(self, obj):
        device = getattr(obj, "authenticator", None)
        return format_html('<span class="ua-badge {}">{}</span>', "is-on" if device and device.confirmed else "",
                           "Set up" if device and device.confirmed else "Not set up")

    @admin.display(description="Last signed in", ordering="last_login")
    def last_seen(self, obj):
        return timezone.localtime(obj.last_login).strftime("%d %b %Y") if obj.last_login else "Never"

    def has_delete_permission(self, request, obj=None):
        return False  # switch "Can sign in" off instead: enquiries keep who handled them

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if obj is None:
            return form

        class WithRequestUser(form):
            def __init__(self, *args, **kw):
                kw["request_user"] = request.user
                super().__init__(*args, **kw)
        return WithRequestUser

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        if obj:
            device = getattr(obj, "authenticator", None)
            if device and device.confirmed:
                left = device.backup_codes.filter(used_at__isnull=True).count()
                when = f" on {timezone.localtime(device.confirmed_at):%d/%m/%Y}" if device.confirmed_at else ""
                two = f"Authenticator app set up{when} · {left} of 10 backup codes left"
            elif settings.ADMIN_TWO_FACTOR:
                two = "Not set up yet (they're asked at their next sign-in)"
            else:
                two = "Not set up (two-step sign-in is off on this computer)"
            context.update(ua_two_step=two, ua_has_password=obj.has_usable_password(),
                           ua_last=timezone.localtime(obj.last_login).strftime("%d %b %Y, %H:%M") if obj.last_login else "Never",
                           ua_joined=timezone.localtime(obj.date_joined).strftime("%d %b %Y"))
        return super().render_change_form(request, context, add, change, form_url, obj)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        if change and hasattr(form, "area_levels"):
            apply_area_access(form.instance, form.area_levels())

    def response_add(self, request, obj, post_url_continue=None):
        if "_save" in request.POST:  # straight to their page to set their admin access
            self.message_user(request, f"{obj.get_full_name() or obj.username} was added. Set what they can open below.",
                              messages.SUCCESS)
            return redirect("admin:auth_user_change", obj.pk)
        return super().response_add(request, obj, post_url_continue)

    def get_urls(self):
        return [path("<int:pk>/send-reset/", self.admin_site.admin_view(self.send_reset_view),
                     name="auth_user_send_reset")] + super().get_urls()

    def send_reset_view(self, request, pk):
        if request.method != "POST" or not self.has_change_permission(request):
            raise PermissionDenied
        user = get_object_or_404(User, pk=pk)
        if not user.email:
            self.message_user(request, "This user has no email address.", messages.ERROR)
            return redirect("admin:auth_user_change", user.pk)
        try:
            send_reset_link(request, user)
        except Exception:  # noqa: BLE001  (mail failures must never crash an admin page)
            log.exception("Could not email a password link to user %s", user.pk)
            self.message_user(request, "The email couldn't be sent. Check the email settings, or use "
                                       "'Set a new password' instead.", messages.ERROR)
        else:
            self.message_user(request, f"A reset link has been emailed to {user.email}.", messages.SUCCESS)
        return redirect("admin:auth_user_change", user.pk)
