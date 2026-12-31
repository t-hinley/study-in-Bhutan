from django.conf import settings

from .content import CONTACT, SOCIAL


def _asset_version():
    """Changes whenever a static file changes, so browsers fetch the new CSS/JS straight away."""
    from pathlib import Path
    folder = Path(settings.BASE_DIR) / "static"
    try:
        return str(int(max(f.stat().st_mtime for f in folder.rglob("*") if f.is_file())))
    except ValueError:
        return "1"


ASSET_V = _asset_version()


def _menu_links():
    """The top menu's Programme dropdown (admin "Programme menu"); called only when a page draws the menu."""
    from .models import MenuLink
    return list(MenuLink.objects.filter(is_active=True))


def _faq_menu():
    """The top menu's FAQ dropdown: [(key, label)] for each category with a question on the website."""
    from .models import faq_groups
    return [(k, label) for k, label, _ in faq_groups()]


def site(request):
    from django.utils.functional import SimpleLazyObject

    from .menu import partner_shown, sections
    return {
        # The gateway sections for the top menu and footer (core/menu.py), worked out only if a page draws them.
        "gate_menu": SimpleLazyObject(sections),
        "contact": CONTACT,
        "social": SOCIAL,
        "menu_links": _menu_links,
        "faq_menu": SimpleLazyObject(_faq_menu),
        # Partner with us switched on in the menus (admin dashboard); the top strip's link follows it.
        "partner_menu": SimpleLazyObject(partner_shown),
        "site_url": settings.SITE_URL.rstrip("/") or request.build_absolute_uri("/").rstrip("/"),
        "asset_v": ASSET_V,
        "staff_idle_seconds": settings.STAFF_IDLE_SECONDS,
    }
