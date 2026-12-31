"""`{{ page.body|infotext }}`: an information page's plain text as safe HTML (staff type plain text in the admin).

- A blank line starts a new paragraph; a single line break stays a line break.
- A paragraph starting with "## " is a subheading.
- Lines starting with "- " make a list.
- Web addresses become links (other websites open in a new tab).
Everything is escaped first, so no HTML typed in the admin reaches the page."""
import re

from django import template
from django.utils.html import escape, urlize
from django.utils.safestring import mark_safe

register = template.Library()


def _inline(text):
    html = urlize(text, autoescape=True)
    return html.replace('<a href="http', '<a target="_blank" rel="noopener nofollow" href="http')


@register.filter
def infotext(value):
    out = []
    for block in re.split(r"\n\s*\n", (value or "").replace("\r\n", "\n").strip()):
        lines = [l.rstrip() for l in block.split("\n") if l.strip()]
        if not lines:
            continue
        if len(lines) == 1 and lines[0].startswith("## "):
            out.append("<h2>%s</h2>" % escape(lines[0][3:].strip()))
        elif all(l.lstrip().startswith("- ") for l in lines):
            out.append("<ul>%s</ul>" % "".join("<li>%s</li>" % _inline(l.lstrip()[2:].strip()) for l in lines))
        else:
            if lines[0].startswith("## "):
                out.append("<h2>%s</h2>" % escape(lines[0][3:].strip()))
                lines = lines[1:]
            out.append("<p>%s</p>" % "<br>".join(_inline(l) for l in lines))
    return mark_safe("\n".join(out))
