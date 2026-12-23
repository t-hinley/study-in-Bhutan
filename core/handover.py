"""Who looks after an enquiry, and handing it over to another counsellor.

A counsellor takes on an enquiry nobody looks after (the "Take on this enquiry" button, or by changing its stage).
Only its counsellor, or an administrator, can hand it over: they offer it to another counsellor with a short note,
and that counsellor accepts (it becomes theirs) or declines (it stays). The offer can be withdrawn while it waits.
Administrators choose the counsellor directly only for an enquiry nobody has, or when its counsellor is switched off. Every step is kept in the enquiry's history (`EnquiryEvent`),
and the other person gets an email (mail failures never stop the change)."""

import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMessage
from django.urls import reverse

from .models import EnquiryEvent, person_name

logger = logging.getLogger(__name__)


def counsellors():
    """Active staff who can work on enquiries (administrators included), A to Z."""
    users = get_user_model().objects.filter(is_active=True, is_staff=True).order_by("first_name", "last_name", "username")
    return [u for u in users if u.is_superuser or u.has_perm("core.change_enquiry")]


GROUP_MINUTES = 10  # stage changes by the same person this close together show as one line


def history(enquiry):
    """The enquiry's History for its page, newest first. Every change stays saved; only the display is shorter:
    stage changes by the same person within GROUP_MINUTES of each other show as one line (the latest stage) with
    `times`, the number of changes it stands for (decided)."""
    out = []
    for ev in enquiry.events.select_related("user"):
        ev.times = 1
        last = out[-1] if out else None
        if (last is not None and ev.kind == "stage" and last.kind == "stage" and ev.user_id == last.user_id
                and (last.first_at - ev.created_at).total_seconds() <= GROUP_MINUTES * 60):
            last.times += 1
            last.first_at = ev.created_at
            continue
        ev.first_at = ev.created_at
        out.append(ev)
    return out


def without_enquiry_access():
    """Active staff (not administrators) who can't be handed enquiries because their Enquiries access isn't Edit.
    Shown to administrators in the Hand over card, so it's clear why someone isn't in the list."""
    users = get_user_model().objects.filter(is_active=True, is_staff=True, is_superuser=False).order_by(
        "first_name", "last_name", "username")
    return [u for u in users if not u.has_perm("core.change_enquiry")]


def can_manage(user, enquiry):
    """Its counsellor, or an administrator."""
    return user.is_superuser or (enquiry.assigned_to_id is not None and enquiry.assigned_to_id == user.pk)


def record(enquiry, user, kind, text):
    EnquiryEvent.objects.create(enquiry=enquiry, user=user, kind=kind, text=text[:400])


def notify(to_user, enquiry, subject, line, request=None):
    """A short email to a counsellor about a hand-over. Never raises."""
    if not to_user or not to_user.email:
        return False
    base = settings.SITE_URL.rstrip("/") or (request.build_absolute_uri("/").rstrip("/") if request else "")
    body = "\n".join([line, "", f"Student: {enquiry.full_name}", f"Wants to study: {enquiry.subject}", "",
                      f"Open it in the admin: {base}{reverse('admin:core_enquiry_change', args=[enquiry.pk])}"])
    try:
        EmailMessage(subject=subject[:200], body=body, from_email=settings.DEFAULT_FROM_EMAIL, to=[to_user.email]).send()
        return True
    except Exception:  # pragma: no cover - depends on the mail server
        logger.exception("Hand-over email not sent for enquiry %s", enquiry.pk)
        return False


__all__ = ["history", "counsellors", "without_enquiry_access", "can_manage", "record", "notify", "person_name"]
