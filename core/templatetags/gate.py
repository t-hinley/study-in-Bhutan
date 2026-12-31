from django import template
from django.utils.safestring import mark_safe

from core.content import GATE_ICONS

register = template.Library()


@register.filter
def gate_icon(name):
    """The inside of a gateway line icon (content.GATE_ICONS), for an <svg viewBox="0 0 24 24">."""
    return mark_safe(GATE_ICONS.get(name, GATE_ICONS["page"]))
