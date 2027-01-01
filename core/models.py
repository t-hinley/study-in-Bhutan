import os
import re
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.dispatch import receiver
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from .content import SECTIONS

LEVELS = [
    ("Diploma", "Diploma"),
    ("Bachelor", "Bachelor's"),
    ("Graduate", "Postgraduate diploma"),
    ("Master", "Master's"),
    ("PhD", "PhD"),
    ("Short", "Short course"),
]
FIELDS = [(f, f) for f in (
    "Engineering & IT", "Architecture", "Business", "Education", "Health", "Science",
    "Environment & agriculture", "Humanities & culture")]


def field_slug(field):
    """Web address of a study area (a FIELDS value), e.g. "Engineering & IT" -> "engineering-it"."""
    return slugify(field)


def field_from_slug(slug):
    return next((f for f, _ in FIELDS if field_slug(f) == slug), None)


def unique_slug(instance, text, field="slug"):
    """A web address part from the name, made unique with -2, -3 ... when needed."""
    base = slugify(text)[:70] or "item"
    slug, n = base, 2
    qs = type(instance)._default_manager.exclude(pk=instance.pk)
    while qs.filter(**{field: slug}).exists():
        slug, n = f"{base}-{n}", n + 1
    return slug


# ---- Intakes -------------------------------------------------------------------------------------------------
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_INTAKE_RE = re.compile(r"^([A-Za-z]{3,9})\.?[\s,/-]*(\d{4})?$")
INTAKES_HELP = ("One intake per line, e.g. 'Jul' or 'Jul 2027'. Each one repeats every year: once the month starts it "
                "is no longer offered and next year's intake is shown instead. Add '| open' when applications are "
                "open, e.g. 'Jul | open'. Students choose one when they apply.")


def parse_intakes(text, today=None):
    """[{'label': 'Jul 2027', 'open': True}, ...] from one intake per line ('Jul 2027 | open').

    A month ('Jul' or 'Jul 2027') is a yearly intake, shown as its next start that has not begun yet; a year only
    sets the first one. Lines that are not a month (e.g. 'Semester 1') are shown as written. Sorted by date.
    """
    today = today or timezone.localdate()
    dated, other, seen = [], [], set()
    for line in (text or "").splitlines():
        label, _, flag = line.partition("|")
        label, is_open = label.strip(), flag.strip().lower() == "open"
        if not label:
            continue
        m = _INTAKE_RE.match(label)
        key = m.group(1)[:3].lower() if m else ""
        if key not in _MONTHS:
            if label[:40] not in seen:
                seen.add(label[:40])
                other.append({"label": label[:40], "open": is_open})
            continue
        month = _MONTHS.index(key) + 1
        year = int(m.group(2)) if m.group(2) else today.year
        if (year, month) <= (today.year, today.month):
            year = today.year if month > today.month else today.year + 1
        text_label = f"{_MONTHS[month - 1].title()} {year}"
        if text_label not in seen:
            seen.add(text_label)
            dated.append(((year, month), {"label": text_label, "open": is_open}))
    return [i for _, i in sorted(dated, key=lambda d: d[0])] + other


# ---- Institutions and programs ------------------------------------------------------------------------------
LOGO_TYPES = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}  # extension -> what Pillow finds
LOGO_MAX_BYTES = 2 * 1024 * 1024


def validate_logo(f):
    """Logos: real PNG, JPG or WebP pictures up to 2 MB (no SVG: it can carry scripts)."""
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in LOGO_TYPES:
        raise ValidationError("The logo must be a PNG, JPG or WebP picture.")
    if f.size > LOGO_MAX_BYTES:
        raise ValidationError("The logo is larger than 2 MB. Please use a smaller picture.")
    from PIL import Image  # the extension is only a label, so check what the file really is
    try:
        f.seek(0)
        with Image.open(f) as im:
            kind = im.format
            im.verify()
    except Exception:
        raise ValidationError("This file is damaged or not a picture.")
    finally:
        f.seek(0)
    if kind != LOGO_TYPES[ext]:
        raise ValidationError("This file does not look like a real PNG, JPG or WebP picture.")


def logo_path(instance, filename):
    # A random name, so uploaded files can't be guessed or overwrite each other.
    return f"logos/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


PHOTO_MAX_BYTES = 5 * 1024 * 1024


def validate_photo(f):
    """Study area photos: real PNG, JPG or WebP pictures up to 5 MB (checked with Pillow, like logos; no SVG)."""
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in LOGO_TYPES:
        raise ValidationError("The photo must be a PNG, JPG or WebP picture.")
    if f.size > PHOTO_MAX_BYTES:
        raise ValidationError("The photo is larger than 5 MB. Please use a smaller picture.")
    from PIL import Image
    try:
        f.seek(0)
        with Image.open(f) as im:
            kind = im.format
            im.verify()
    except Exception:
        raise ValidationError("This file is damaged or not a picture.")
    finally:
        f.seek(0)
    if kind != LOGO_TYPES[ext]:
        raise ValidationError("This file does not look like a real PNG, JPG or WebP picture.")


def campus_photo_path(instance, filename):
    return f"campus-photos/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


def area_photo_path(instance, filename):
    return f"area-photos/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


class Institution(models.Model):
    name = models.CharField(max_length=160, unique=True)
    short_name = models.CharField(max_length=20, blank=True, help_text="For example CST. Shown on cards.")
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="colleges",
                               verbose_name="Part of",
                               help_text="For a college of a university, choose the university (one level only).")
    town = models.CharField(max_length=80, blank=True, help_text="For example Phuentsholing.")
    district = models.CharField(max_length=80, blank=True, verbose_name="Dzongkhag")
    description = models.TextField(max_length=1200, blank=True)
    website_url = models.URLField(blank=True, verbose_name="Website")
    colour = models.CharField(max_length=7, default="#7A1E2C", help_text="Badge colour on the cards, e.g. #7A1E2C.")
    logo = models.ImageField(upload_to=logo_path, blank=True, validators=[validate_logo],
                             help_text="PNG, JPG or WebP, up to 2 MB. Square pictures look best (shown in a circle).")
    photo = models.ImageField(upload_to=campus_photo_path, blank=True, validators=[validate_photo], verbose_name="Campus photo",
                              help_text="PNG, JPG or WebP, up to 5 MB. Shown behind the logo on the college's card.")
    show_on_website = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=100)
    slug = models.SlugField(max_length=80, unique=True, blank=True, help_text="Web address. Filled in automatically.")
    intakes = models.TextField(blank=True, help_text=INTAKES_HELP)  # shown on study area pages (migration 0017)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name

    @property
    def intake_list(self):
        return parse_intakes(self.intakes)

    @property
    def label(self):
        return self.short_name or self.name

    @property
    def photo_url(self):
        """The campus photo through our own address (hidden colleges' photos aren't shown), with a version for caching."""
        if not self.photo:
            return ""
        version = os.path.splitext(os.path.basename(self.photo.name))[0][:8]
        return reverse("core:institution_photo", args=[self.slug]) + "?v=" + version

    @property
    def logo_url(self):
        """The logo through our own address (hidden colleges' logos aren't shown), with a version for caching."""
        if not self.logo:
            return ""
        version = os.path.splitext(os.path.basename(self.logo.name))[0][:8]
        return reverse("core:institution_logo", args=[self.slug]) + "?v=" + version

    @property
    def place(self):
        parts = [self.town] + ([self.district] if self.district != self.town else [])
        return ", ".join(p for p in parts if p)

    def clean(self):
        if self.colour and not re.fullmatch(r"#[0-9A-Fa-f]{6}", self.colour):
            raise ValidationError({"colour": "Use a colour like #7A1E2C."})
        if self.parent_id:
            if self.parent_id == self.pk:
                raise ValidationError({"parent": "An institution can't be part of itself."})
            if self.parent.parent_id:
                raise ValidationError({"parent": "Choose a university that is not itself part of another one."})
            if self.pk and self.colleges.exists():
                raise ValidationError({"parent": "This institution has its own colleges, so it can't be part of another one."})

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.short_name or self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("core:institution", args=[self.slug])


class OfferingQuerySet(models.QuerySet):
    def live(self):
        return self.filter(institution__show_on_website=True).select_related("institution", "institution__parent")


class Offering(models.Model):
    """What a college offers: one study area at one level, ticked on its admin page ("What you can study here";
    decided, migration 0017). The website's study areas, levels, college counts and tables come from these, not from
    programs, so programs need not be kept up to date."""
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name="offerings")
    field = models.CharField(max_length=40, choices=FIELDS, verbose_name="Study area")
    level = models.CharField(max_length=10, choices=LEVELS)

    objects = OfferingQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["institution", "field", "level"], name="one_offering_per_level")]
        ordering = ["institution", "field", "level"]

    def __str__(self):
        return f"{self.institution.label}: {self.field} ({self.get_level_display()})"


class ProgramQuerySet(models.QuerySet):
    def live(self):
        return self.filter(is_active=True, institution__show_on_website=True).select_related(
            "institution", "institution__parent")


class Program(models.Model):
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name="programs")
    name = models.CharField(max_length=180, verbose_name="Program name")
    level = models.CharField(max_length=10, choices=LEVELS)
    field = models.CharField(max_length=40, choices=FIELDS, verbose_name="Field of study")
    duration = models.CharField(max_length=60, blank=True, help_text="For example: 4 years, full time.")
    fee_usd = models.PositiveIntegerField(null=True, blank=True, verbose_name="Yearly fee (US$)",
                                          help_text="Tuition for international students per year, in US dollars. "
                                                    "Empty: shown as 'Fee on request'.")
    fee_note = models.CharField(max_length=120, blank=True,
                                help_text="Optional, e.g. 'Nu 95,000 for SAARC students'.")
    intakes = models.TextField(blank=True, help_text=INTAKES_HELP)
    apply_by = models.DateField(null=True, blank=True, verbose_name="Apply by",
                                help_text="Application deadline. Programs can be sorted by it.")
    description = models.TextField(max_length=1500, blank=True, help_text="60 to 120 words: what students learn and who it suits.")
    entry_requirements = models.TextField(max_length=1000, blank=True)
    is_active = models.BooleanField(default=True, verbose_name="Show on website")
    details_confirmed = models.BooleanField(default=False, help_text="Tick when the fee, intakes and deadline have "
                                            "been checked with the college. Until then the page says they may change.")
    slug = models.SlugField(max_length=90, unique=True, blank=True, help_text="Web address. Filled in automatically.")
    updated_at = models.DateTimeField(auto_now=True)

    objects = ProgramQuerySet.as_manager()

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.institution.label})"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, f"{self.institution.short_name or self.institution.name} {self.name}")
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        # Programs have no page of their own (decided): the site shows study areas only.
        return reverse("core:area", args=[field_slug(self.field)])

    @property
    def intake_list(self):
        return parse_intakes(self.intakes)

    @property
    def is_open(self):
        return any(i["open"] for i in self.intake_list)


# ---- Enquiries ------------------------------------------------------------------------------------------------
class Enquiry(models.Model):
    NEW, CONTACTED, APPLIED, OFFER, ENROLLED, CLOSED = "new", "contacted", "applied", "offer", "enrolled", "closed"
    class SyncStatus(models.TextChoices):
        OFF = "off", "Not sent (Airtable was off)"
        PENDING = "pending", "Sending"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    STATUSES = [(NEW, "New"), (CONTACTED, "Contacted"), (APPLIED, "Applied to college"), (OFFER, "Offer received"),
                (ENROLLED, "Enrolled"), (CLOSED, "Closed")]

    program = models.ForeignKey(Program, null=True, blank=True, on_delete=models.SET_NULL, related_name="enquiries")
    program_name = models.CharField(max_length=260, blank=True, help_text="Kept even if the program is removed later.")
    full_name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=30)
    residence = models.CharField(max_length=80, blank=True, verbose_name="Country of residence")
    citizenship = models.CharField(max_length=80, verbose_name="Country of citizenship")
    field = models.CharField(max_length=40, choices=FIELDS, blank=True, verbose_name="Study area")
    level = models.CharField(max_length=10, choices=LEVELS, blank=True, verbose_name="Study level")
    intake = models.CharField(max_length=40, blank=True, verbose_name="Preferred intake")
    education = models.CharField(max_length=160, blank=True, verbose_name="Highest qualification")
    english = models.CharField(max_length=80, blank=True, verbose_name="English test or score")
    message = models.TextField(max_length=1500, blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default=NEW)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="enquiries", limit_choices_to={"is_staff": True})
    staff_notes = models.TextField(blank=True, help_text="Only staff see these.")
    handover_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="handover_offers", verbose_name="Offered to",
                                    help_text="A hand-over waiting for this counsellor to accept.")
    handover_note = models.CharField(max_length=300, blank=True, verbose_name="Hand-over note")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Received")
    # Copy in Airtable (core/airtable.py): enquiry details and progress only
    airtable_status = models.CharField("Airtable", max_length=10, choices=SyncStatus.choices,
                                       default=SyncStatus.OFF, db_index=True)
    airtable_id = models.CharField("Airtable record ID", max_length=30, blank=True)
    airtable_synced_at = models.DateTimeField("Last sent to Airtable", null=True, blank=True)
    airtable_error = models.CharField("Airtable error", max_length=300, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "enquiries"

    def __str__(self):
        return f"{self.full_name} – {self.subject}"

    @property
    def subject(self):
        """What they asked about: the study area and level (older enquiries: the program)."""
        if self.field:
            return self.field + (f" ({self.get_level_display()})" if self.level else "")
        if self.level:
            return self.get_level_display()
        return self.program_name or "General enquiry"


class EnquiryEvent(models.Model):
    """History of an enquiry for staff: counsellor and stage changes, hand-overs (offered, accepted, declined,
    withdrawn). Shown on the admin enquiry page; never to the student."""
    enquiry = models.ForeignKey(Enquiry, on_delete=models.CASCADE, related_name="events")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    kind = models.CharField(max_length=20, default="note")
    text = models.CharField(max_length=400)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return self.text


DOC_TYPES = {".pdf": "PDF", ".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".doc": "DOC", ".docx": "DOCX"}
DOC_MAX_BYTES = 10 * 1024 * 1024


def validate_document(f):
    """Student documents: PDF, JPG, PNG or Word up to 10 MB, and the file really is what its extension says."""
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in DOC_TYPES:
        raise ValidationError("Use a PDF, JPG, PNG or Word file.")
    if f.size > DOC_MAX_BYTES:
        raise ValidationError("The file is larger than 10 MB. Please use a smaller file.")
    f.seek(0)
    head = f.read(8)
    f.seek(0)
    kind = DOC_TYPES[ext]
    ok = {"PDF": head.startswith(b"%PDF-"), "DOCX": head.startswith(b"PK\x03\x04"),
          "DOC": head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")}.get(kind)
    if kind in ("JPEG", "PNG"):
        from PIL import Image
        try:
            with Image.open(f) as im:
                ok = im.format == kind
                im.verify()
        except Exception:
            ok = False
        finally:
            f.seek(0)
    if not ok:
        raise ValidationError("This file does not look like a real " + ext.lstrip(".").upper() + " file.")


def document_path(instance, filename):
    # A random name: the original name is kept only in original_name.
    return f"documents/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


class Document(models.Model):
    """A student's document kept with their enquiry (admin enquiry page, "Documents" card). Private: saved under a
    random name in MEDIA_ROOT and downloaded only through the admin by staff who can open the enquiry."""
    KINDS = [("passport", "Passport"), ("transcript", "Academic transcript"), ("english", "English test result"),
             ("offer", "Offer letter"), ("visa", "Visa"), ("other", "Other")]
    enquiry = models.ForeignKey(Enquiry, on_delete=models.CASCADE, related_name="documents")
    file = models.FileField(upload_to=document_path, validators=[validate_document])
    original_name = models.CharField(max_length=200)
    kind = models.CharField(max_length=20, choices=KINDS, default="other", verbose_name="Type")
    size = models.PositiveIntegerField(default=0)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Uploaded")

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return self.original_name

    @property
    def ext(self):
        return os.path.splitext(self.original_name)[1].lstrip(".").upper() or "FILE"


@receiver(models.signals.post_delete, sender="core.Document")
def _remove_deleted_document(sender, instance, **kwargs):
    _delete_file(instance.file)


def person_name(user):
    return (user.get_full_name() or user.username) if user else "Nobody"


# ---- Page content -----------------------------------------------------------------------------------------------
FAQ_CATEGORIES = [
    ("studying", "Studying in Bhutan"),
    ("applying", "Applying"),
    ("costs", "Costs and scholarships"),
    ("visa", "Visa and arrival"),
    ("life", "Student life"),
]
FAQ_CATEGORY_SLUGS = {k: k.replace("_", "-") for k, _ in FAQ_CATEGORIES}


class Faq(models.Model):
    """A question on the FAQ page (`/faq/`, top menu "FAQ"), grouped by category (December 2026)."""
    category = models.CharField(max_length=20, choices=FAQ_CATEGORIES, default="studying")
    question = models.CharField(max_length=200)
    answer = models.TextField(max_length=1500)
    sort_order = models.PositiveIntegerField(default=100)
    is_active = models.BooleanField(default=True, verbose_name="Show on website")

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "FAQ"
        verbose_name_plural = "FAQs"

    def __str__(self):
        return self.question


def faq_groups():
    """[(key, label, [faqs])] for every category with a question shown on the website, in FAQ_CATEGORIES order."""
    by = {}
    for f in Faq.objects.filter(is_active=True):
        by.setdefault(f.category, []).append(f)
    return [(k, label, by[k]) for k, label in FAQ_CATEGORIES if k in by]


class InfoPageQuerySet(models.QuerySet):
    def live(self):
        return self.filter(is_active=True).exclude(body="")


class InfoPage(models.Model):
    """An information page in one of the gateway sections (design option A, December 2026; admin "Information pages"):
    e.g. Scholarships, Visa and immigration, Accommodation, Study visits. Staff write them; a page is on the website
    (its section's page, the top menu, the home page's "Useful information" and service cards) only while switched on
    and with text. Address `/<section>/<page address>/`. Migration 0034 made the first ones as empty drafts."""
    SECTION_CHOICES = [(s, t) for s, t, _ in SECTIONS]
    section = models.CharField("Menu section", max_length=30, choices=SECTION_CHOICES)
    title = models.CharField(max_length=90)
    slug = models.SlugField("Page address", max_length=60,
                            help_text="The end of its address, e.g. scholarships. Letters, numbers and hyphens.")
    summary = models.CharField("Short summary", max_length=160, blank=True,
                               help_text="One line, shown in the menu's section page and on cards.")
    body = models.TextField("Text", blank=True)
    sort_order = models.PositiveIntegerField("Order in lists", default=100)
    is_active = models.BooleanField("Show on website", default=False)
    updated_at = models.DateTimeField(auto_now=True)

    objects = InfoPageQuerySet.as_manager()

    class Meta:
        ordering = ["section", "sort_order", "title"]
        verbose_name = "information page"
        verbose_name_plural = "Information pages"
        constraints = [models.UniqueConstraint(fields=["section", "slug"], name="infopage_section_slug")]

    def __str__(self):
        return self.title

    def clean(self):
        self.slug = slugify(self.slug or self.title)[:60]
        if self.is_active and not self.body.strip():
            raise ValidationError({"body": "Write the page's text before showing it on the website."})

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)[:60]
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("core:info_page", args=[self.section, self.slug])

    @property
    def section_title(self):
        return dict(self.SECTION_CHOICES).get(self.section, "")


class MenuLink(models.Model):
    """A link in the top menu's "Programme" dropdown (decided December 2026: the menu was the one "DGI Summer Programme"
    link; staff now add, change, hide and reorder its links in the admin, "Programme menu"). Opens in a new tab when it
    goes to another website. No links shown = no "Programme" menu."""
    title = models.CharField("Link text", max_length=60)
    url = models.CharField("Link address", max_length=500,
                           help_text="A full address (https://...) or a page on this site starting with /.")
    sort_order = models.PositiveIntegerField("Order in lists", default=100)
    is_active = models.BooleanField(default=True, verbose_name="Show on website")

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "Programme menu link"
        verbose_name_plural = "Programme menu"

    def __str__(self):
        return self.title

    @property
    def external(self):
        return not self.url.startswith("/")

    def clean(self):
        from django.core.exceptions import ValidationError
        from django.core.validators import URLValidator
        u = (self.url or "").strip()
        self.url = u
        if u.startswith("/") and not u.startswith("//"):
            return
        try:
            URLValidator(schemes=["https", "http"])(u)
        except ValidationError:
            raise ValidationError({"url": "Enter a full address starting with https://, or a page on this site starting with /."})


class CostItem(models.Model):
    """A row in the home page's "Rough monthly costs": entered in ngultrum (Nu.); the website converts it to the
    visitor's chosen currency at the day's rates (`core/currency.py`)."""
    item = models.CharField(max_length=80)
    nu_from = models.PositiveIntegerField("From (Nu.)")
    nu_to = models.PositiveIntegerField("To (Nu.)", null=True, blank=True)
    sort_order = models.PositiveIntegerField(default=100)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "living cost"
        verbose_name_plural = "living costs"

    def __str__(self):
        return self.item

    def clean(self):
        if self.nu_to is not None and self.nu_from is not None and self.nu_to < self.nu_from:
            raise ValidationError({"nu_to": "Make this the same as From or more."})

    @property
    def amounts(self):
        """{currency code: "60 to 120"} at the latest rates (Nu. always)."""
        from . import currency
        return currency.amounts(self.nu_from, self.nu_to)


class CurrencyRates(models.Model):
    """One row: the latest exchange rates for 1 Nu. (`core/currency.py`), fetched by the server at most once a day."""
    rates = models.JSONField(default=dict)
    rates_date = models.DateTimeField(null=True, blank=True)   # when the rate service last updated them
    fetched_at = models.DateTimeField(null=True, blank=True)   # when we last got them
    tried_at = models.DateTimeField(null=True, blank=True)     # last attempt, successful or not

    class Meta:
        verbose_name = verbose_name_plural = "currency rates"


# ---- Two-step admin sign-in ---------------------------------------------------------------------------------------
class AuthenticatorDevice(models.Model):
    """A staff member's authenticator app, for two-step admin sign-in. Deleting it makes them set up the app
    again at their next sign-in (e.g. after losing their phone)."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="authenticator")
    secret = models.CharField(max_length=64, editable=False)
    confirmed = models.BooleanField("Set up", default=False)
    last_used_step = models.BigIntegerField(default=-1, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    confirmed_at = models.DateTimeField("Set up on", null=True, blank=True)

    class Meta:
        verbose_name = "authenticator app"
        verbose_name_plural = "authenticator apps"

    def __str__(self):
        return f"Authenticator app – {self.user.get_username()}"


class BackupCode(models.Model):
    """Single-use backup codes for two-step sign-in when the phone is lost. Only a keyed hash is stored."""

    device = models.ForeignKey(AuthenticatorDevice, on_delete=models.CASCADE, related_name="backup_codes")
    code_hash = models.CharField(max_length=64, editable=False)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "backup code"


# ---- Remove logo files that are no longer used --------------------------------------------------------------------
def _delete_file(field_file):
    if field_file and field_file.name:
        try:
            field_file.storage.delete(field_file.name)
        except OSError:
            pass


@receiver(models.signals.pre_save, sender="core.Institution")
def _replace_logo(sender, instance, **kwargs):
    if sender is not Institution or not instance.pk:
        return
    old = Institution.objects.filter(pk=instance.pk).values("logo", "photo").first() or {}
    gone = [old[n] for n in ("logo", "photo") if old.get(n) and old[n] != (getattr(instance, n).name if getattr(instance, n) else "")]
    if gone:
        instance._old_logo = gone


@receiver(models.signals.post_save, sender="core.Institution")
def _remove_replaced_logo(sender, instance, **kwargs):
    old = getattr(instance, "_old_logo", None) if sender is Institution else None
    if old:
        from django.core.files.storage import default_storage
        for name in old:  # a replaced or removed logo or campus photo
            try:
                default_storage.delete(name)
            except OSError:
                pass
        del instance._old_logo


@receiver(models.signals.post_delete, sender="core.Institution")
def _remove_logo_of_deleted(sender, instance, **kwargs):
    if sender is Institution:
        _delete_file(instance.logo)
        _delete_file(instance.photo)


class StudyAreaPhoto(models.Model):
    """A photo for a study area's card on the home page and /programs/ (design A, decided: the photo across the top of
    the card, the icon overlapping its lower edge). One row per FIELDS value (migration 0019); no photo = the icon card."""
    field = models.CharField(max_length=40, choices=FIELDS, unique=True, verbose_name="Study area")
    photo = models.ImageField(upload_to=area_photo_path, blank=True, validators=[validate_photo])
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "study area photo"
        verbose_name_plural = "study area photos"

    def __str__(self):
        return self.field

    @property
    def photo_url(self):
        if not self.photo:
            return ""
        version = os.path.splitext(os.path.basename(self.photo.name))[0][:8]
        return reverse("core:area_photo", args=[field_slug(self.field)]) + "?v=" + version


@receiver(models.signals.pre_save, sender="core.StudyAreaPhoto")
def _remove_old_area_photo(sender, instance, **kwargs):
    """A replaced or removed study area photo is deleted from the disk."""
    if not instance.pk:
        return
    old = StudyAreaPhoto.objects.filter(pk=instance.pk).values_list("photo", flat=True).first()
    if old and old != (instance.photo.name if instance.photo else ""):
        try:
            instance.photo.storage.delete(old)
        except OSError:
            pass


@receiver(models.signals.post_delete, sender="core.StudyAreaPhoto")
def _remove_photo_of_deleted_area(sender, instance, **kwargs):
    _delete_file(instance.photo)


def slide_photo_path(instance, filename):
    return f"home-slides/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


SLIDE_VIDEO_MAX_BYTES = 100 * 1024 * 1024  # 100 MB (Nginx: client_max_body_size 110m on the Home page slides address)


def slide_video_path(instance, filename):
    # under videos/ so the live site's Nginx sends it from the same internal /protected-media/videos/ location
    return f"videos/slides/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


def validate_slide_video(f):
    """A slide's video: MP4 or WebM up to 100 MB, and the file really is one (the same check as the home page video)."""
    if f.size > SLIDE_VIDEO_MAX_BYTES:
        raise ValidationError("The video is larger than 100 MB. Please use a shorter clip (about 10 to 30 seconds).")
    validate_video(f)


class HomeSlide(models.Model):
    """One slide of the home page photo slideshow (design B, decided): a college or a promotion, each with its own photo,
    a small label and a headline; no buttons (decided). The first slide is always the home page's own photo and heading."""
    COLLEGE, PROMO = "college", "promo"
    KINDS = [(COLLEGE, "A college"), (PROMO, "A promotion")]
    kind = models.CharField("What it shows", max_length=10, choices=KINDS, default=COLLEGE)
    institution = models.ForeignKey(Institution, null=True, blank=True, on_delete=models.CASCADE, related_name="slides",
                                    verbose_name="College")
    label = models.CharField("Small label", max_length=40, blank=True)
    headline = models.CharField(max_length=90, blank=True)
    photo = models.ImageField(upload_to=slide_photo_path, blank=True, validators=[validate_photo])
    video = models.FileField(upload_to=slide_video_path, blank=True, validators=[validate_slide_video])
    show_text = models.BooleanField("Show words over it", default=True,
                                    help_text="Off: only the photo or video shows (for a video with its own words).")
    is_active = models.BooleanField("Show on website", default=True)
    sort_order = models.PositiveIntegerField("Order in lists", default=100)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "home page slide"
        verbose_name_plural = "home page slides"

    def __str__(self):
        return self.heading

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.kind == self.COLLEGE and self.show_text and not self.institution_id:
            raise ValidationError({"institution": "Choose the college this slide shows."})
        if self.kind == self.PROMO and self.show_text and not self.headline.strip():
            raise ValidationError({"headline": "Write the headline for this promotion."})
        if not self.photo and not self.video:
            raise ValidationError({"photo": "Upload a photo or a video for this slide."})
        if self.kind == self.PROMO:
            self.institution = None

    @property
    def heading(self):
        if self.headline:
            return self.headline
        return f"Study at {self.institution.name}" if self.institution_id else "Slide"

    @property
    def pill(self):
        """The small label above the headline: the college's name and town, else the label (or "News")."""
        if self.kind == self.COLLEGE and self.institution_id:
            i = self.institution
            return f"{i.name} · {i.town}" if i.town else i.name
        return self.label or "News"

    @property
    def photo_url(self):
        if not self.photo:
            return ""
        version = os.path.splitext(os.path.basename(self.photo.name))[0][:8]
        return reverse("core:slide_photo", args=[self.pk]) + "?v=" + version

    @property
    def video_url(self):
        if not self.video:
            return ""
        version = os.path.splitext(os.path.basename(self.video.name))[0][:8]
        return reverse("core:slide_video", args=[self.pk]) + "?v=" + version

    @property
    def video_type(self):
        return "video/webm" if self.video.name.lower().endswith(".webm") else "video/mp4"

    @classmethod
    def live(cls):
        """Slides shown on the website: switched on, with a photo or a video, and (college slides) a college shown."""
        qs = cls.objects.filter(is_active=True).select_related("institution").exclude(photo="", video="")
        # a college slide with no college (words switched off) shows; one with a hidden college doesn't
        return [s for s in qs if s.kind == cls.PROMO or not s.institution_id or s.institution.show_on_website]


@receiver(models.signals.pre_save, sender="core.HomeSlide")
def _remove_old_slide_photo(sender, instance, **kwargs):
    if not instance.pk:
        return
    old = HomeSlide.objects.filter(pk=instance.pk).values("photo", "video").first() or {}
    for name in ("photo", "video"):  # a replaced or removed photo or video is deleted from the disk
        now = getattr(instance, name)
        if old.get(name) and old[name] != (now.name if now else ""):
            try:
                now.storage.delete(old[name])
            except OSError:
                pass


@receiver(models.signals.post_delete, sender="core.HomeSlide")
def _remove_photo_of_deleted_slide(sender, instance, **kwargs):
    _delete_file(instance.photo)
    _delete_file(instance.video)


class HomePhoto(models.Model):
    """The first slide's photo, behind the home page's own heading and line (decided, December 2026: the built-in
    campus photo is only 1080 × 810 pixels and looks soft on laptops). One row, made when first needed; empty = the
    built-in photo `static/images/bhutan-lake.jpg` (the lake photo, January 2027; before it the valley photo, then `bhutan-campus.jpg`). Changed from the Home page slides list ("First slide")."""
    photo = models.ImageField(upload_to=slide_photo_path, blank=True, validators=[validate_photo])
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "home page photo"

    @classmethod
    def current(cls):
        return cls.objects.first()

    @property
    def photo_url(self):
        if not self.photo:
            return ""
        return reverse("core:home_photo") + "?v=" + os.path.splitext(os.path.basename(self.photo.name))[0][:8]


def intl_photo_path(instance, filename):
    return f"intl-photos/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


class IntlPhoto(models.Model):
    """The photo on the left of the International students page's header (design B, decided December 2026: it fills
    the left part of the card). One row, made when first needed; empty = the globe icon as before. Admin
    "International students photo" under Settings opens it straight away."""
    photo = models.ImageField(upload_to=intl_photo_path, blank=True, validators=[validate_photo])
    alt = models.CharField("Describe the photo", max_length=150, blank=True,
                           help_text="For people who can't see it, for example Students outside a college in Bhutan.")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "international students photo"
        verbose_name_plural = "international students photo"

    def __str__(self):
        return "International students photo"

    @classmethod
    def current(cls):
        return cls.objects.first()

    @property
    def photo_url(self):
        if not self.photo:
            return ""
        return reverse("core:intl_photo") + "?v=" + os.path.splitext(os.path.basename(self.photo.name))[0][:8]


@receiver(models.signals.pre_save, sender="core.IntlPhoto")
def _remove_old_intl_photo(sender, instance, **kwargs):
    if not instance.pk:
        return
    old = IntlPhoto.objects.filter(pk=instance.pk).values_list("photo", flat=True).first()
    if old and old != (instance.photo.name if instance.photo else ""):
        try:
            instance.photo.storage.delete(old)
        except OSError:
            pass


def promo_photo_path(instance, filename):
    return f"promo-photos/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


class HomePromo(models.Model):
    """A promotion above the home page video, beside "Why choose Bhutan" (design B, decided December 2026: a photo banner
    with the title and a few lines of text near the top, and a small label (bottom left) and a button (bottom right); first one: the summer programme). One row, made by migration
    0026, switched off until its title is filled in. The link opens in a new tab. With no video the banner sits there
    on its own; switched off, the video is alone as before."""
    show_on_website = models.BooleanField("Show on website", default=False)
    tag = models.CharField("Small label", max_length=80, blank=True, default="Summer programme")
    title = models.CharField(max_length=80, blank=True)
    text = models.TextField("Text", max_length=300, blank=True)
    button = models.CharField("Button text", max_length=30, default="Find out more")
    link = models.URLField("Link", max_length=500, default="https://summerprogramme.dgi.edu.bt/")
    photo = models.ImageField(upload_to=promo_photo_path, blank=True, validators=[validate_photo])
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "home page promotion"
        verbose_name_plural = "home page promotion"

    def __str__(self):
        return "Home page promotion"

    def clean(self):
        if self.show_on_website and not self.title.strip():
            raise ValidationError({"title": "Type a title before showing it on the website."})

    @classmethod
    def current(cls):
        """The promotion to show on the home page, or None."""
        p = cls.objects.filter(show_on_website=True).first()
        return p if p and p.title.strip() and p.link else None

    @property
    def photo_url(self):
        if not self.photo:
            return ""
        return reverse("core:home_promo_photo") + "?v=" + os.path.splitext(os.path.basename(self.photo.name))[0][:8]


@receiver(models.signals.pre_save, sender="core.HomePromo")
def _remove_old_promo_photo(sender, instance, **kwargs):
    if not instance.pk:
        return
    old = HomePromo.objects.filter(pk=instance.pk).values_list("photo", flat=True).first()
    if old and old != (instance.photo.name if instance.photo else ""):
        try:
            instance.photo.storage.delete(old)
        except OSError:
            pass


def photo_size(field_file):
    """(width, height) of an uploaded photo, or None if it can't be read."""
    try:
        return (field_file.width, field_file.height) if field_file else None
    except (OSError, ValueError):
        return None


@receiver(models.signals.pre_save, sender="core.HomePhoto")
def _remove_old_home_photo(sender, instance, **kwargs):
    if not instance.pk:
        return
    old = HomePhoto.objects.filter(pk=instance.pk).values_list("photo", flat=True).first()
    if old and old != (instance.photo.name if instance.photo else ""):
        try:
            instance.photo.storage.delete(old)
        except OSError:
            pass


class ReportDownload(models.Model):
    """Audit log: every report downloaded from the admin Reports page (who, which report, period, file type, rows)."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    username = models.CharField(max_length=150, blank=True)
    report = models.CharField(max_length=40)
    file_type = models.CharField(max_length=10)
    period = models.CharField(max_length=60, blank=True)
    rows = models.PositiveIntegerField(default=0)
    ip = models.CharField(max_length=64, blank=True, verbose_name="Address")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Downloaded")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "report download"
        verbose_name_plural = "report downloads"

    def __str__(self):
        return f"{self.report} ({self.file_type}) by {self.username or '-'}"


FB_VIDEO_HOSTS = {"facebook.com", "www.facebook.com", "m.facebook.com", "web.facebook.com", "fb.watch"}


def clean_facebook_video_url(url):
    """A Facebook video link -> its https://www.facebook.com/... form; ValueError if it isn't one."""
    from urllib.parse import urlsplit, urlunsplit
    parts = urlsplit((url or "").strip())
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or host not in FB_VIDEO_HOSTS:
        raise ValueError("Paste the link of a video on Facebook (it starts with https://www.facebook.com/ or https://fb.watch/).")
    if host == "fb.watch":
        if len(parts.path.strip("/")) < 3:
            raise ValueError("This fb.watch link has no video in it.")
        return urlunsplit(("https", "fb.watch", parts.path, "", ""))
    path = parts.path
    if not re.search(r"/(videos|reel|watch)\b|/share/v/", path) and "v=" not in parts.query:
        raise ValueError("This is not a video link. On the video, use Share, then Copy link.")
    query = "&".join(q for q in parts.query.split("&") if q.startswith("v="))
    return urlunsplit(("https", "www.facebook.com", path, query, ""))


YT_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be", "www.youtube-nocookie.com"}
YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def clean_youtube_url(url):
    """A YouTube video link (watch, youtu.be, Shorts, live, embed) -> https://www.youtube.com/watch?v=<id>;
    ValueError if it isn't one."""
    from urllib.parse import parse_qs, urlsplit
    parts = urlsplit((url or "").strip())
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("https", "http") or host not in YT_HOSTS:
        raise ValueError("Paste the link of a video on YouTube (it starts with https://www.youtube.com/ or https://youtu.be/).")
    bits = [b for b in parts.path.split("/") if b]
    vid = ""
    if host == "youtu.be":
        vid = bits[0] if bits else ""
    elif bits[:1] == ["watch"]:
        vid = (parse_qs(parts.query).get("v") or [""])[0]
    elif len(bits) >= 2 and bits[0] in ("shorts", "live", "embed", "v"):
        vid = bits[1]
    if not YT_ID.match(vid):
        raise ValueError("This is not a video link. On the video, use Share, then Copy.")
    return "https://www.youtube.com/watch?v=" + vid


def clean_youtube_channel_url(url):
    """A YouTube channel link (@handle, /channel/, /c/, /user/) -> https://www.youtube.com/<path>; ValueError if not."""
    from urllib.parse import urlsplit
    parts = urlsplit((url or "").strip())
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("https", "http") or host not in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        raise ValueError("Paste the link of a YouTube channel (it starts with https://www.youtube.com/).")
    bits = [b for b in parts.path.split("/") if b]
    ok = (len(bits) >= 1 and re.match(r"^@[\w.-]{2,100}$", bits[0])) or \
         (len(bits) >= 2 and bits[0] in ("channel", "c", "user") and re.match(r"^[\w.-]{2,100}$", bits[1]))
    if not ok:
        raise ValueError("This is not a channel link. Open the channel and copy the address, for example https://www.youtube.com/@name.")
    return "https://www.youtube.com/" + "/".join(bits[:1] if bits[0].startswith("@") else bits[:2])


def cover_path(instance, filename):
    # The home page video's cover picture was removed (migration 0032); kept because older migrations name it.
    return f"covers/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


VIDEO_MAX_BYTES = 1024 * 1024 * 1024  # 1 GB (Nginx: client_max_body_size 1100m on the Home page video address)


def validate_video(f):
    """Home page video file: MP4 or WebM up to 1 GB, and the file really is one."""
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in (".mp4", ".webm"):
        raise ValidationError("Use an MP4 or WebM video.")
    if f.size > VIDEO_MAX_BYTES:
        raise ValidationError("The video is larger than 1 GB. Please use a shorter or smaller video.")
    f.seek(0)
    head = f.read(12)
    f.seek(0)
    ok = head[4:8] == b"ftyp" if ext == ".mp4" else head.startswith(b"\x1a\x45\xdf\xa3")
    if not ok:
        raise ValidationError("This file does not look like a real " + ext.lstrip(".").upper() + " video.")


def video_path(instance, filename):
    return f"videos/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


class HomeVideo(models.Model):
    """The promotional video beside "Why choose Bhutan" on the home page (one row, made by migration 0008).
    Three ways to play it (decided, all kept): an uploaded video in our own player (nothing suggested after it), or a
    Facebook or YouTube video link (YouTube added December 2026), loaded only after the visitor presses play."""
    SOURCES = [("upload", "Uploaded video"), ("facebook", "Facebook link"), ("youtube", "YouTube link")]
    source = models.CharField(max_length=10, choices=SOURCES, default="facebook", verbose_name="Play from")
    video_file = models.FileField(upload_to=video_path, blank=True, validators=[validate_video], verbose_name="Video file")
    facebook_url = models.URLField(max_length=500, blank=True, verbose_name="Facebook video link")
    youtube_url = models.URLField(max_length=500, blank=True, verbose_name="YouTube video link")
    courtesy = models.CharField("Video courtesy", max_length=120, blank=True,
                                help_text='Shown under the video as "Video courtesy: ...". Leave empty for none.')
    channel_url = models.URLField("YouTube channel link", max_length=300, blank=True,
                                  help_text="Optional: shown under the video as a link to the channel.")
    title = models.CharField(max_length=80, blank=True, default="See student life in Bhutan")
    show_on_website = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "home page video"
        verbose_name_plural = "home page video"

    def __str__(self):
        return "Home page video"

    def clean(self):
        if self.channel_url:
            try:
                self.channel_url = clean_youtube_channel_url(self.channel_url)
            except ValueError as e:
                raise ValidationError({"channel_url": str(e)})
        if self.facebook_url:
            try:
                self.facebook_url = clean_facebook_video_url(self.facebook_url)
            except ValueError as e:
                raise ValidationError({"facebook_url": str(e)})
        if self.youtube_url:
            try:
                self.youtube_url = clean_youtube_url(self.youtube_url)
            except ValueError as e:
                raise ValidationError({"youtube_url": str(e)})
        if self.show_on_website and self.source == "youtube" and not self.youtube_url:
            raise ValidationError({"youtube_url": "Paste the video link before showing it on the website."})
        if self.show_on_website and self.source == "facebook" and not self.facebook_url:
            raise ValidationError({"facebook_url": "Paste the video link before showing it on the website."})
        if self.show_on_website and self.source == "upload" and not self.video_file:
            raise ValidationError({"video_file": "Upload the video before showing it on the website."})

    @property
    def ready(self):
        if self.source == "upload":
            return bool(self.video_file)
        return bool(self.youtube_url) if self.source == "youtube" else bool(self.facebook_url)

    @classmethod
    def current(cls):
        """The video to show on the home page, or None."""
        v = cls.objects.filter(show_on_website=True).first()
        return v if v and v.ready else None

    @property
    def video_url(self):
        if not self.video_file:
            return ""
        version = os.path.splitext(os.path.basename(self.video_file.name))[0][:8]
        return reverse("core:home_video_file") + "?v=" + version

    @property
    def video_type(self):
        return "video/webm" if self.video_file.name.lower().endswith(".webm") else "video/mp4"

    @property
    def link_url(self):
        """The video on its own site (opened without JavaScript)."""
        return self.youtube_url if self.source == "youtube" else self.facebook_url

    @property
    def youtube_embed(self):
        """YouTube's privacy-enhanced player (no cookies until play), started by the visitor's click; rel=0 keeps the
        end suggestions to the same channel."""
        vid = self.youtube_url.rsplit("v=", 1)[-1] if self.youtube_url else ""
        return ("https://www.youtube-nocookie.com/embed/%s?rel=0&playsinline=1" % vid) if vid else ""

    @property
    def embed_url(self):
        from urllib.parse import urlencode
        return "https://www.facebook.com/plugins/video.php?" + urlencode(
            {"href": self.facebook_url, "show_text": "false", "width": "1280"})



@receiver(models.signals.pre_save, sender="core.HomeVideo")
def _remove_old_cover(sender, instance, **kwargs):
    """A replaced or removed video file is deleted from the disk."""
    if not instance.pk:
        return
    old = HomeVideo.objects.filter(pk=instance.pk).values("video_file").first() or {}
    for name in ("video_file",):
        f = getattr(instance, name)
        if old.get(name) and old[name] != (f.name if f else ""):
            try:
                f.storage.delete(old[name])
            except OSError:
                pass


PASSWORD_HISTORY = 5  # a new password can't be the current one or any of the 4 before it


class PasswordHistory(models.Model):
    """Earlier password hashes (never the passwords), so a used password can't be chosen again
    (`passwords.NotUsedBeforeValidator`). Filled from a pre_save hook on User in `signals.py`."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="password_history")
    password = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


# ---- News & events and student stories (gateway design stage 5, December 2026) ---------------------------------
def _replace_old_file(model, instance, field):
    """Remove a record's old picture when it is replaced or cleared (pre_save)."""
    if not instance.pk:
        return
    old = model.objects.filter(pk=instance.pk).values_list(field, flat=True).first()
    new = getattr(instance, field)
    if old and old != (new.name if new else ""):
        try:
            new.storage.delete(old)
        except OSError:
            pass


def news_photo_path(instance, filename):
    return f"news-photos/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


class NewsQuerySet(models.QuerySet):
    def live(self):
        return self.filter(is_active=True, published_on__lte=timezone.localdate())

    def upcoming_events(self):
        today = timezone.localdate()
        return self.live().filter(kind=NewsItem.EVENT).filter(
            models.Q(ends_on__gte=today) | models.Q(ends_on__isnull=True, starts_on__gte=today)).order_by("starts_on", "title")

    def news(self):
        return self.live().filter(kind=NewsItem.NEWS).order_by("-published_on", "-pk")


class NewsItem(models.Model):
    """A piece of news or an event (admin "News & events"). News is listed newest first; an event shows under
    "Upcoming events" until its last day, then moves to "Past events". On the website only while switched on and from
    its "Show from" date. Address `/news-and-events/<page address>/`."""
    NEWS, EVENT = "news", "event"
    KINDS = [(NEWS, "News"), (EVENT, "Event")]
    kind = models.CharField("What it is", max_length=10, choices=KINDS, default=NEWS)
    title = models.CharField(max_length=120)
    slug = models.SlugField("Page address", max_length=80, unique=True, blank=True)
    summary = models.CharField("Short summary", max_length=200, blank=True)
    body = models.TextField("Text", blank=True)
    photo = models.ImageField(upload_to=news_photo_path, blank=True, validators=[validate_photo])
    published_on = models.DateField("Show from", default=timezone.localdate)
    starts_on = models.DateField("Event date", null=True, blank=True)
    ends_on = models.DateField("Last day", null=True, blank=True, help_text="Only for events of more than one day.")
    place = models.CharField("Where", max_length=120, blank=True)
    link_url = models.URLField("More information link", max_length=500, blank=True)
    is_active = models.BooleanField("Show on website", default=False)
    updated_at = models.DateTimeField(auto_now=True)

    objects = NewsQuerySet.as_manager()

    class Meta:
        ordering = ["-published_on", "-pk"]
        verbose_name = "news or event"
        verbose_name_plural = "News & events"

    def __str__(self):
        return self.title

    def clean(self):
        errors = {}
        if self.kind == self.EVENT and not self.starts_on:
            errors["starts_on"] = "Give the event's date."
        if self.starts_on and self.ends_on and self.ends_on < self.starts_on:
            errors["ends_on"] = "The last day can't be before the event date."
        if self.is_active and not (self.body.strip() or self.summary.strip()):
            errors["body"] = "Write a summary or text before showing it on the website."
        if self.link_url and not self.link_url.startswith("https://"):
            errors["link_url"] = "Enter a full address starting with https://"
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.kind == self.NEWS:
            self.starts_on = self.ends_on = None
            self.place = ""
        if not self.slug:
            self.slug = unique_slug(self, self.title)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("core:news_item", args=[self.slug])

    @property
    def is_event(self):
        return self.kind == self.EVENT

    @property
    def is_past(self):
        last = self.ends_on or self.starts_on
        return bool(self.is_event and last and last < timezone.localdate())

    @property
    def photo_url(self):
        if not self.photo:
            return ""
        return reverse("core:news_photo", args=[self.slug]) + "?v=" + os.path.splitext(os.path.basename(self.photo.name))[0][:8]


@receiver(models.signals.pre_save, sender="core.NewsItem")
def _remove_old_news_photo(sender, instance, **kwargs):
    _replace_old_file(NewsItem, instance, "photo")


@receiver(models.signals.post_delete, sender="core.NewsItem")
def _remove_news_photo(sender, instance, **kwargs):
    _delete_file(instance.photo)


def story_photo_path(instance, filename):
    return f"story-photos/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


class StudentStory(models.Model):
    """A student's own story (admin "Student stories"): name, where they come from, what and where they study, a short
    quote and their story. Shown only with the student's agreement ("They agreed to share it") and while switched on
    (decided: the website collects nothing, so staff add stories the students have given them). Address
    `/student-stories/<page address>/`."""
    name = models.CharField("Student's name", max_length=80, help_text="As they want it shown, e.g. a first name only.")
    slug = models.SlugField("Page address", max_length=80, unique=True, blank=True)
    home = models.CharField("From", max_length=80, blank=True)
    institution = models.ForeignKey("core.Institution", on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="stories", verbose_name="College")
    studies = models.CharField("What they study", max_length=120, blank=True)
    quote = models.CharField("Short quote", max_length=220)
    body = models.TextField("Their story", blank=True)
    photo = models.ImageField(upload_to=story_photo_path, blank=True, validators=[validate_photo])
    consent = models.BooleanField("They agreed to share it", default=False)
    sort_order = models.PositiveIntegerField("Order in lists", default=100)
    is_active = models.BooleanField("Show on website", default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name = "student story"
        verbose_name_plural = "Student stories"

    def __str__(self):
        return self.name

    @classmethod
    def live(cls):
        return cls.objects.filter(is_active=True, consent=True).select_related("institution")

    def clean(self):
        if self.is_active and not self.consent:
            raise ValidationError({"consent": "Only show a story the student agreed to share."})

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("core:story", args=[self.slug])

    @property
    def photo_url(self):
        if not self.photo:
            return ""
        return reverse("core:story_photo", args=[self.slug]) + "?v=" + os.path.splitext(os.path.basename(self.photo.name))[0][:8]

    @property
    def initials(self):
        return "".join(w[0] for w in self.name.split()[:2]).upper()


@receiver(models.signals.pre_save, sender="core.StudentStory")
def _remove_old_story_photo(sender, instance, **kwargs):
    _replace_old_file(StudentStory, instance, "photo")


@receiver(models.signals.post_delete, sender="core.StudentStory")
def _remove_story_photo(sender, instance, **kwargs):
    _delete_file(instance.photo)


def news_header_path(instance, filename):
    return f"news-header/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


class NewsPhoto(models.Model):
    """The photo behind the News & events page's header (design B, decided December 2026: full width under a navy
    shade, "Stay in the loop"). One row, made when first needed; empty = the built-in campus photo. Admin
    "News & events photo" under Website pages opens it straight away."""
    photo = models.ImageField(upload_to=news_header_path, blank=True, validators=[validate_photo])
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "news & events photo"
        verbose_name_plural = "news & events photo"

    def __str__(self):
        return "News & events photo"

    @classmethod
    def current(cls):
        return cls.objects.first()

    @property
    def photo_url(self):
        if not self.photo:
            return ""
        return reverse("core:news_header_photo") + "?v=" + os.path.splitext(os.path.basename(self.photo.name))[0][:8]


@receiver(models.signals.pre_save, sender="core.NewsPhoto")
def _remove_old_news_header(sender, instance, **kwargs):
    _replace_old_file(NewsPhoto, instance, "photo")


class MenuSetting(models.Model):
    """Switches for the top menu, set from the admin dashboard (December 2026, decided). One row, made by migration
    0038. Off: the section is left out of the top menu, the folded menu, the footer's Explore column and (Partner with
    us) the top strip's "For institutions & agents" link; its page and information pages still open by address."""
    show_partner = models.BooleanField("Partner with us in the menu", default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "top menu"
        verbose_name_plural = "top menu"

    def __str__(self):
        return "Top menu"

    @classmethod
    def current(cls):
        return cls.objects.first() or cls(show_partner=True)
