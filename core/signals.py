from django.contrib import messages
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
