"""Emails for a new enquiry: one to the team inbox(es), and a short reply to the student. Never raise."""

import logging

from django.conf import settings
from django.core.cache import cache
from django.core.mail import EmailMessage
from django.urls import reverse
from django.utils import timezone

from .content import CONTACT

logger = logging.getLogger(__name__)
SITE_NAME = "Study in Bhutan"
FIELDS = ["program_name", "full_name", "email", "phone", "citizenship", "intake", "education", "english", "message"]


def send_team_email(enquiry, request=None):
    if not settings.ENQUIRY_NOTIFICATION_EMAILS:
        return False
    lines = ["New enquiry from the Study in Bhutan website", ""]
    for name in FIELDS:
        value = getattr(enquiry, name) or ("General enquiry" if name == "program_name" else "-")
        label = "Program" if name == "program_name" else str(enquiry._meta.get_field(name).verbose_name)
        lines.append(f"{label[:1].upper() + label[1:]}: {value}")
    base = settings.SITE_URL.rstrip("/") or (request.build_absolute_uri("/").rstrip("/") if request else "")
    lines += ["", f"Received: {timezone.localtime(enquiry.created_at):%d %b %Y %I:%M %p}",
              f"Open in the admin: {base}{reverse('admin:core_enquiry_change', args=[enquiry.pk])}"]
    try:
        EmailMessage(subject=f"New enquiry: {enquiry.full_name} – {enquiry.program_name or 'General enquiry'}"[:200],
                     body="\n".join(lines), from_email=settings.DEFAULT_FROM_EMAIL,
                     to=settings.ENQUIRY_NOTIFICATION_EMAILS, reply_to=[enquiry.email]).send()
        return True
    except Exception:  # pragma: no cover - depends on the mail server
        logger.exception("Team email not sent for enquiry %s", enquiry.pk)
        return False


def _allowed(key, limit, seconds):
    cache.add(key, 0, seconds)
    try:
        return cache.incr(key) <= limit
    except ValueError:
        cache.set(key, 1, seconds)
        return True


def send_student_email(enquiry, request=None):
    """A short 'we have your enquiry' email. Limited, so the form can't be used to email strangers."""
    if not settings.STUDENT_CONFIRMATION_EMAILS:
        return False
    from .security import client_ip
    ip = client_ip(request) if request is not None else "unknown"
    if not (_allowed(f"confirm-ip:{ip}", 5, 3600) and _allowed(f"confirm-to:{enquiry.email.lower()}", 3, 86400)):
        logger.warning("Student email not sent to %s: sending limit reached", enquiry.email)
        return False
    first = enquiry.full_name.split()[0]
    lines = [f"Hi {first},", "", "Thank you for your interest in studying in Bhutan. We have received your enquiry"
             + (f" about {enquiry.program_name}." if enquiry.program_name else "."), ""]
    if enquiry.intake:
        lines += [f"Preferred intake: {enquiry.intake}", ""]
    lines += ["A counsellor will contact you within two working days to check your documents and explain the next "
              "steps. Sending this enquiry is free and does not commit you to anything.", "",
              "Kind regards,", SITE_NAME]
    if CONTACT["operator"]:
        lines.append(CONTACT["operator"])
    reply_to = [CONTACT["email"]] if CONTACT["email"] else list(settings.ENQUIRY_NOTIFICATION_EMAILS[:1])
    try:
        EmailMessage(subject=f"We've received your enquiry – {SITE_NAME}", body="\n".join(lines),
                     from_email=settings.DEFAULT_FROM_EMAIL, to=[enquiry.email], reply_to=reply_to or None).send()
        return True
    except Exception:  # pragma: no cover
        logger.exception("Student email not sent to %s", enquiry.email)
        return False
