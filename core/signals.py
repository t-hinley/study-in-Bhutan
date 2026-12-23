from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db.models.signals import post_save, pre_save
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.dispatch import receiver

from . import security


@receiver(user_login_failed)
def on_login_failed(sender, credentials, request=None, **kwargs):
    if request is not None:
        security.record_failure(request, str(credentials.get("username", "")))


@receiver(user_logged_in)
def on_login(sender, request, user, **kwargs):
    if user.is_staff and request is not None and hasattr(request, "_messages"):
        messages.success(request, "Login successful!", extra_tags="toast")


@receiver(pre_save, sender=get_user_model())
def remember_old_password(sender, instance, raw=False, **kwargs):
    """When a password changes (any page: change, reset, admin), keep the old hash for the "not used before" rule."""
    if raw or not instance.pk:
        return
    old = sender.objects.filter(pk=instance.pk).values_list("password", flat=True).first()
    if old and old != instance.password:
        from .passwords import remember_old_password as keep
        keep(instance.pk, old)


# ---- Airtable copy of every enquiry (core/airtable.py) -----------------------------------------------------
from .models import Enquiry  # noqa: E402

# Saves that only touch these fields change nothing Airtable shows, so they are not sent.
_NOT_IN_AIRTABLE = {"updated_at", "handover_to", "handover_note", "staff_notes",
                    "airtable_status", "airtable_id", "airtable_synced_at", "airtable_error"}


@receiver(post_save, sender=Enquiry)
def enquiry_saved_send_to_airtable(sender, instance, created, update_fields=None, raw=False, **kwargs):
    if raw:
        return  # loading fixtures
    if update_fields and set(update_fields) <= _NOT_IN_AIRTABLE:
        return
    from . import airtable
    airtable.queue(instance.pk)
