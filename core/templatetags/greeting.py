"""The admin header greeting: Good morning / Good afternoon / Good evening instead of "Welcome back" (decided).

The server picks it from the site's clock (TIME_ZONE, Asia/Thimphu); admin_ui.js then sets it again from the
person's own computer clock, so someone working from another country is greeted for their own time of day."""

from django import template
from django.utils import timezone

register = template.Library()


def greeting_for(hour):
    """5:00-11:59 morning, 12:00-16:59 afternoon, otherwise evening (the same hours as admin_ui.js)."""
    if 5 <= hour < 12:
        return "Good morning"
    if 12 <= hour < 17:
        return "Good afternoon"
    return "Good evening"


@register.simple_tag
def greeting():
    return greeting_for(timezone.localtime().hour)
