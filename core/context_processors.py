from django.conf import settings

from .content import CONTACT, SOCIAL, SUMMER_URL


def _asset_version():
    """Changes whenever a static file changes, so browsers fetch the new CSS/JS straight away."""
    from pathlib import Path
    folder = Path(settings.BASE_DIR) / "static"
    try:
        return str(int(max(f.stat().st_mtime for f in folder.rglob("*") if f.is_file())))
    except ValueError:
        return "1"


ASSET_V = _asset_version()


def site(request):
    return {
        "contact": CONTACT,
        "social": SOCIAL,
        "summer_url": SUMMER_URL,
        "site_url": settings.SITE_URL.rstrip("/") or request.build_absolute_uri("/").rstrip("/"),
        "asset_v": ASSET_V,
        "staff_idle_seconds": settings.STAFF_IDLE_SECONDS,
    }
