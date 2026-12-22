from django import forms
from django.contrib import admin
from django.db.models import Count
from django.utils.html import format_html

from .models import AuthenticatorDevice, CostItem, Enquiry, Faq, Institution, Program


class AssignedFilter(admin.SimpleListFilter):
    title = "assigned to"
    parameter_name = "assigned"

    def lookups(self, request, model_admin):
        return [("me", "Me"), ("none", "Nobody yet")]

    def queryset(self, request, queryset):
        if self.value() == "me":
            return queryset.filter(assigned_to=request.user)
        if self.value() == "none":
            return queryset.filter(assigned_to__isnull=True)
        return queryset


@admin.register(Enquiry)
class EnquiryAdmin(admin.ModelAdmin):
    list_display = ("full_name", "subject_cell", "citizenship", "status", "assigned_to", "created_at")
    list_filter = ("status", AssignedFilter, "field", "level", "created_at")
    list_editable = ("status",)
    search_fields = ("full_name", "email", "phone", "program_name", "citizenship")
    date_hierarchy = "created_at"
    list_per_page = 50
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

    def has_add_permission(self, request):
        return False  # enquiries come from the website form

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "assigned_to":
            from django.contrib.auth import get_user_model
            kwargs["queryset"] = get_user_model().objects.filter(is_staff=True, is_active=True)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class InstitutionForm(forms.ModelForm):
    """The college page in the admin: plain boxes (no "Currently/Change" or add/edit icons), examples as placeholders."""

    class Meta:
        model = Institution
        fields = ("name", "short_name", "website_url", "description", "parent", "town", "district",
                  "logo", "colour", "show_on_website", "sort_order", "slug")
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
            "slug": forms.TextInput(attrs={"placeholder": "Filled in from the short name"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # "Part of": only universities (institutions that aren't part of another), never itself.
        parents = Institution.objects.filter(parent__isnull=True)
        if self.instance.pk:
            parents = parents.exclude(pk=self.instance.pk)
        self.fields["parent"].queryset = parents
        self.fields["parent"].empty_label = "Not part of a university"
        self.fields["slug"].required = False
        self.fields["logo"].error_messages["invalid_image"] = "This file is damaged or not a picture (use PNG, JPG or WebP)."
        widget = self.fields["parent"].widget
        self.fields["parent"].widget = getattr(widget, "widget", widget)  # no edit/add/delete/view icons
        for name in ("name", "short_name", "website_url", "description", "town", "district", "slug", "colour",
                     "parent", "logo", "sort_order"):
            self.fields[name].help_text = ""

    def clean_colour(self):
        return (self.cleaned_data.get("colour") or "").upper()


@admin.register(Institution)
class InstitutionAdmin(admin.ModelAdmin):
    """Cards page (`admin/core/institution/change_form.html`): Institution, Where it is, Logo, Programs, side panel."""
    form = InstitutionForm
    change_form_template = "admin/core/institution/change_form.html"
    list_display = ("name", "short_name", "parent", "town", "program_count", "show_on_website", "sort_order")
    list_filter = ("show_on_website", "parent")
    list_editable = ("show_on_website", "sort_order")
    search_fields = ("name", "short_name", "town", "district")

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("parent").annotate(n=Count("programs"))

    @admin.display(description="Programs", ordering="n")
    def program_count(self, obj):
        return obj.n

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        context["programs"] = list(obj.programs.order_by("field", "level", "name")) if obj else []
        return super().render_change_form(request, context, add, change, form_url, obj)


@admin.register(Program)
class ProgramAdmin(admin.ModelAdmin):
    list_display = ("name", "institution", "level", "field", "fee_cell", "apply_by", "details_confirmed", "is_active")
    list_filter = ("is_active", "details_confirmed", "level", "field", "institution")
    list_editable = ("is_active",)
    search_fields = ("name", "institution__name", "institution__short_name")
    list_select_related = ("institution",)
    list_per_page = 50
    save_as = True
    fieldsets = (
        (None, {"fields": ("institution", "name", "level", "field", "duration")}),
        ("Fees, intakes and deadline", {"fields": ("fee_usd", "fee_note", "intakes", "apply_by", "details_confirmed")}),
        ("Page text", {"fields": ("description", "entry_requirements")}),
        ("Website", {"fields": ("is_active", "slug")}),
    )

    @admin.display(description="Yearly fee", ordering="fee_usd")
    def fee_cell(self, obj):
        return f"US${obj.fee_usd:,}" if obj.fee_usd else "-"


@admin.register(Faq)
class FaqAdmin(admin.ModelAdmin):
    list_display = ("question", "sort_order", "is_active")
    list_editable = ("sort_order", "is_active")


@admin.register(CostItem)
class CostItemAdmin(admin.ModelAdmin):
    list_display = ("item", "per_month", "sort_order")
    list_editable = ("per_month", "sort_order")


@admin.register(AuthenticatorDevice)
class AuthenticatorDeviceAdmin(admin.ModelAdmin):
    """Administrators only. Delete someone's app (lost phone) and they set it up again at their next sign-in."""
    list_display = ("user", "set_up", "confirmed_at")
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
