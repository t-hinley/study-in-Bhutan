"""Reports for the admin (copied from SD Education's `reports.py`, keep them alike): enquiries received, enquiries by
study area and counsellor progress, as CSV, PDF or Word.

Administrators only (the page refuses everyone else). Every download is written to `ReportDownload` (the audit log)
and the `core.audit` log. CSV cells that start like a formula are made safe."""
import csv
import io
import logging
import re
from datetime import datetime, time, timedelta

from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from django.utils.text import slugify

from .models import FIELDS, LEVELS, Enquiry

audit_log = logging.getLogger("core.audit")

ENQUIRIES, AREAS, PROGRESS = "enquiries", "areas", "progress"
REPORTS = [
    (ENQUIRIES, "Enquiries received in the period"),
    (AREAS, "Enquiries by study area"),
    (PROGRESS, "Counsellor progress"),
]
FORMATS = [("csv", "CSV (opens in Excel)"), ("pdf", "PDF"), ("docx", "Word (.docx)")]

# Report page cards: short name, a hover title, a small icon (24x24 outline paths).
REPORT_CARDS = {
    ENQUIRIES: ("Enquiries", "Every enquiry received in the period, with the student's details, stage and counsellor.",
                '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 6.5L12 13l8.5-6.5"/>'),
    AREAS: ("Study areas", "How many enquiries each study area and level received in the period, and where they are now.",
            '<path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11v5c3 2.5 9 2.5 12 0v-5"/>'),
    PROGRESS: ("Counsellor progress", "Per counsellor: enquiries assigned, open now, received in the period, enrolled and closed.",
               '<path d="M4 20V10M10 20V4M16 20v-8M22 20H2"/>'),
}
FORMAT_CARDS = {"csv": ("CSV", "Opens in Excel"), "pdf": ("PDF", "Print or share"), "docx": ("Word", ".docx document")}
OPEN_STAGES = [Enquiry.NEW, Enquiry.CONTACTED, Enquiry.APPLIED, Enquiry.OFFER]


class ReportForm(forms.Form):
    report = forms.ChoiceField(choices=REPORTS, label="Report", initial=ENQUIRIES)
    fmt = forms.ChoiceField(choices=FORMATS, label="File type", initial="csv")
    date_from = forms.DateField(required=False, label="From", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    date_to = forms.DateField(required=False, label="To", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))

    def clean(self):
        data = super().clean()
        a, b = data.get("date_from"), data.get("date_to")
        if a and b and a > b:
            self.add_error("date_to", "The end date must be on or after the start date.")
        return data


def _bounds(date_from, date_to):
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(date_from, time.min), tz) if date_from else None
    end = timezone.make_aware(datetime.combine(date_to + timedelta(days=1), time.min), tz) if date_to else None
    return start, end


def _in_range(qs, field, start, end):
    if start:
        qs = qs.filter(**{f"{field}__gte": start})
    if end:
        qs = qs.filter(**{f"{field}__lt": end})
    return qs


def period(date_from, date_to):
    if date_from and date_to:
        return f"{date_from:%d %b %Y} to {date_to:%d %b %Y}"
    if date_from:
        return f"From {date_from:%d %b %Y}"
    if date_to:
        return f"Up to {date_to:%d %b %Y}"
    return "All dates"


def _day(dt):
    return timezone.localtime(dt).strftime("%d %b %Y") if dt else ""


def _who(user):
    return (user.get_full_name() or user.username) if user else "Not assigned"


def build(report, date_from=None, date_to=None):
    """Return {title, subtitle, headers, rows, name} for one report."""
    start, end = _bounds(date_from, date_to)
    sub = f"{period(date_from, date_to)}  |  Generated {timezone.localtime():%d %b %Y %H:%M}"
    received = _in_range(Enquiry.objects.all(), "created_at", start, end)
    if report == ENQUIRIES:
        qs = received.select_related("assigned_to").order_by("-created_at")
        rows = [[_day(e.created_at), e.full_name, e.email, e.phone, e.residence, e.citizenship,
                 e.get_field_display() or "Not sure yet", e.get_level_display() or "Not sure yet",
                 e.education, e.english, e.get_status_display(), _who(e.assigned_to)] for e in qs]
        return {"title": "Enquiries received", "subtitle": sub, "name": "enquiries",
                "headers": ["Received", "Name", "Email", "Mobile", "Residence", "Citizenship", "Study area", "Level",
                            "Highest qualification", "English", "Stage", "Counsellor"],
                "rows": rows}
    if report == AREAS:
        counts = (received.values("field", "level")
                  .annotate(total=Count("id"), new=Count("id", filter=Q(status=Enquiry.NEW)),
                            open=Count("id", filter=Q(status__in=OPEN_STAGES[1:])),
                            enrolled=Count("id", filter=Q(status=Enquiry.ENROLLED)),
                            closed=Count("id", filter=Q(status=Enquiry.CLOSED))))
        area_order = {k: i for i, (k, _) in enumerate(FIELDS)}
        level_order = {k: i for i, (k, _) in enumerate(LEVELS)}
        areas, levels = dict(FIELDS), dict(LEVELS)
        counts = sorted(counts, key=lambda c: (area_order.get(c["field"], 99), level_order.get(c["level"], 99)))
        rows = [[areas.get(c["field"], "Not sure yet"), levels.get(c["level"], "Not sure yet"), c["total"], c["new"],
                 c["open"], c["enrolled"], c["closed"]] for c in counts]
        if rows:
            rows.append(["All study areas", "", *[sum(r[i] for r in rows) for i in range(2, 7)]])
        return {"title": "Enquiries by study area", "subtitle": sub, "name": "study-areas",
                "headers": ["Study area", "Level", "Enquiries", "New", "In progress", "Enrolled", "Closed"],
                "rows": rows}
    # Counsellor progress: everyone who can sign in to the admin or has enquiries.
    people = (get_user_model().objects.filter(Q(is_staff=True, is_active=True) | Q(enquiries__isnull=False))
              .distinct().order_by("first_name", "last_name", "username"))
    rows = []
    for p in people:
        by = {r["status"]: r["n"] for r in Enquiry.objects.filter(assigned_to=p).values("status").annotate(n=Count("id"))}
        mine_in = received.filter(assigned_to=p)
        rows.append([_who(p), sum(by.values()), sum(by.get(s, 0) for s in OPEN_STAGES), mine_in.count(),
                     mine_in.filter(status=Enquiry.ENROLLED).count(), by.get(Enquiry.ENROLLED, 0), by.get(Enquiry.CLOSED, 0)])
    unassigned = received.filter(assigned_to__isnull=True).count()
    rows.sort(key=lambda r: (-r[1], r[0].casefold()))
    rows.append(["Not assigned yet", Enquiry.objects.filter(assigned_to__isnull=True).count(),
                 Enquiry.objects.filter(assigned_to__isnull=True, status__in=OPEN_STAGES).count(), unassigned, 0, 0, 0])
    return {"title": "Counsellor progress", "subtitle": sub, "name": "counsellor-progress",
            "headers": ["Counsellor", "Enquiries assigned", "Open now", "Received in period", "Of those, enrolled",
                        "Enrolled (all time)", "Closed (all time)"],
            "rows": rows}


# ---- file writers -------------------------------------------------------------------------------------------

_SAFE_NUMBER = re.compile(r"^[+\-]?\d[\d ]*$")


def csv_safe(value):
    """Stop a spreadsheet from running a cell that starts like a formula (=, +, -, @); +61412345678 stays a number."""
    s = "" if value is None else str(value)
    if s and (s[0] in "=@\t\r" or (s[0] in "+-" and not _SAFE_NUMBER.match(s))):
        return "'" + s
    return s


def to_csv(rep):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([rep["title"], rep["subtitle"]])
    w.writerow(rep["headers"])
    for r in rep["rows"]:
        w.writerow([csv_safe(c) for c in r])
    return ("\ufeff" + buf.getvalue()).encode("utf-8"), "text/csv; charset=utf-8"  # BOM so Excel shows accents


def to_docx(rep):
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.shared import Emu, Pt, RGBColor

    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = sec.page_height, sec.page_width
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Emu(int(914400 * 0.6)))
    doc.add_heading(f"Study in Bhutan - {rep['title']}", level=1)
    p = doc.add_paragraph(rep["subtitle"])
    p.runs[0].font.color.rgb = RGBColor(0x6B, 0x52, 0x57)
    doc.add_paragraph(f"{len(rep['rows'])} row(s). Confidential: contains personal information.")
    if rep["rows"]:
        t = doc.add_table(rows=1, cols=len(rep["headers"]))
        t.style = "Light Grid Accent 2"
        for i, h in enumerate(rep["headers"]):
            t.rows[0].cells[i].text = h
        for r in rep["rows"]:
            cells = t.add_row().cells
            for i, v in enumerate(r):
                cells[i].text = str(v)
        for row in t.rows:
            for c in row.cells:
                for para in c.paragraphs:
                    for run in para.runs:
                        run.font.size = Pt(8)
    else:
        doc.add_paragraph("No records for this period.")
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def to_pdf(rep):
    from xml.sax.saxutils import escape

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    ss = getSampleStyleSheet()
    cell = ParagraphStyle("c", parent=ss["BodyText"], fontSize=7.5, leading=9)
    head = ParagraphStyle("h", parent=cell, textColor=colors.white, fontName="Helvetica-Bold")
    title = ParagraphStyle("t", parent=ss["Title"], textColor=colors.HexColor("#7a1e2c"))
    buf = io.BytesIO()

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.grey)
        canvas.drawString(12 * mm, 8 * mm, "Study in Bhutan - Confidential: contains personal information")
        canvas.drawRightString(landscape(A4)[0] - 12 * mm, 8 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=12 * mm, bottomMargin=16 * mm, title=rep["title"])
    story = [Paragraph(f"Study in Bhutan - {escape(rep['title'])}", title),
             Paragraph(escape(rep["subtitle"]) + f"  |  {len(rep['rows'])} row(s)", ss["BodyText"]), Spacer(1, 6)]
    if rep["rows"]:
        data = [[Paragraph(escape(h), head) for h in rep["headers"]]]
        data += [[Paragraph(escape(str(v)), cell) for v in r] for r in rep["rows"]]
        t = Table(data, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#7a1e2c")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#fff6ea")]),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#ead9cf")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        story.append(t)
    else:
        story.append(Paragraph("No records for this period.", ss["BodyText"]))
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue(), "application/pdf"


WRITERS = {"csv": (to_csv, "csv"), "pdf": (to_pdf, "pdf"), "docx": (to_docx, "docx")}


def record(request, report, fmt, date_from, date_to, rows):
    """Audit log: who downloaded which report, for which period, as which file, how many rows."""
    from .models import ReportDownload
    from .security import client_ip
    ip = client_ip(request)
    when = period(date_from, date_to)
    ReportDownload.objects.create(user=request.user, username=request.user.get_username(), report=report,
                                  file_type=fmt, period=when, rows=rows, ip=ip)
    audit_log.info("report_export user=%s ip=%s report=%s fmt=%s period=%s rows=%s",
                   request.user.get_username(), ip, report, fmt, when, rows)


def response(rep, fmt):
    write, ext = WRITERS[fmt]
    body, ctype = write(rep)
    r = HttpResponse(body, content_type=ctype)
    r["Content-Disposition"] = f'attachment; filename="study-in-bhutan-{slugify(rep["name"])}-{timezone.localdate():%Y-%m-%d}.{ext}"'
    r["Cache-Control"] = "no-store"
    r["X-Content-Type-Options"] = "nosniff"
    return r
