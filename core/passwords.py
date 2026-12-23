"""Password rule: a new password can't be one you have used before (the current one or the 4 before it)."""
from django.contrib.auth.hashers import check_password
from django.core.exceptions import ValidationError

from .models import PASSWORD_HISTORY, PasswordHistory

MESSAGE = f"You have used this password before. Choose one that isn't one of your last {PASSWORD_HISTORY} passwords."


class NotUsedBeforeValidator:
    def validate(self, password, user=None):
        if user is None or not user.pk:
            return  # a new account has no earlier passwords
        from django.contrib.auth import get_user_model
        current = get_user_model().objects.filter(pk=user.pk).values_list("password", flat=True).first()
        earlier = list(PasswordHistory.objects.filter(user_id=user.pk).values_list("password", flat=True)[:PASSWORD_HISTORY - 1])
        for encoded in [current] + earlier:
            if encoded and check_password(password, encoded):
                raise ValidationError(MESSAGE, code="password_used_before")

    def get_help_text(self):
        return f"Not one of your last {PASSWORD_HISTORY} passwords."


def remember_old_password(user_id, old_hash):
    """Keep the hash being replaced, and only as many as the rule needs."""
    if not old_hash or old_hash.startswith("!"):  # no usable password
        return
    PasswordHistory.objects.create(user_id=user_id, password=old_hash)
    keep = PasswordHistory.objects.filter(user_id=user_id).values_list("pk", flat=True)[:PASSWORD_HISTORY - 1]
    PasswordHistory.objects.filter(user_id=user_id).exclude(pk__in=list(keep)).delete()
