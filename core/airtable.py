"""Keep a copy of every enquiry in Airtable, for monitoring and reporting (copied from SD Education's; keep them alike).

Design rules:
* The enquiry is always saved in our own database first. Airtable is updated afterwards, in the background,
  so a slow or broken Airtable never blocks the enquiry form or a counsellor's page, and never loses an enquiry.
* One Airtable row per enquiry. It is created for a new enquiry and updated when the stage or counsellor changes.
  Several quick changes are sent together as one update.
* Each enquiry records whether its copy is up to date, when it was sent and the last error. Failed sends are
  resent by the admin action or by `python manage.py sync_airtable` (schedule it every 15 minutes).
* Only enquiry details and progress go to Airtable. Staff notes, documents, hand-over notes and History never do.

Settings (.env): AIRTABLE_TOKEN, AIRTABLE_BASE_ID, AIRTABLE_TABLE (default "Study in Bhutan enquiries", its own
table, so it never mixes with SD Education's "Enquiries" if both use the same base). Setup: AIRTABLE_GUIDE.md.
"""
import json
import logging
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import timezone as dt_timezone

from django.conf import settings
from django.db import connections, transaction
from django.utils import timezone

from .models import Enquiry

log = logging.getLogger(__name__)

try:  # certifi avoids certificate errors on some macOS Python installs
    import certifi
    _SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except Exception:  # pragma: no cover - falls back to the system certificates
    _SSL_CONTEXT = ssl.create_default_context()

API = "https://api.airtable.com/v0"

# Column names in Airtable must match these exactly (see AIRTABLE_GUIDE.md).
COLUMNS = ["Name", "Email", "Mobile", "Country of Residence", "Citizenship", "Study Area", "Study Level",
           "Highest Qualification", "English Test", "Message", "Stage", "Counsellor", "Received", "Website ID"]


def is_configured():
    return bool(settings.AIRTABLE_TOKEN and settings.AIRTABLE_BASE_ID)


def _person(user):
    return (user.get_full_name() or user.get_username()) if user else ""


def build_fields(e):
    """Our enquiry -> one Airtable row. Keys are the Airtable column names."""
    return {
        "Name": e.full_name,
        "Email": e.email,
        "Mobile": e.phone,
        "Country of Residence": e.residence,
        "Citizenship": e.citizenship,
        "Study Area": e.get_field_display() if e.field else (e.program_name or ""),
        "Study Level": e.get_level_display() if e.level else "",
        "Highest Qualification": e.education,
        "English Test": e.english,
        "Message": e.message,
        "Stage": e.get_status_display(),
        "Counsellor": _person(e.assigned_to),
        "Received": e.created_at.astimezone(dt_timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "Website ID": e.pk,
    }


class AirtableError(Exception):
    pass


def _table_url():
    return f"{API}/{settings.AIRTABLE_BASE_ID}/{urllib.parse.quote(settings.AIRTABLE_TABLE, safe='')}"


def _request(method, url, payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {settings.AIRTABLE_TOKEN}",
        "Content-Type": "application/json",
        "User-Agent": "studyinbhutan-website/1.0",
    })
    try:
        with urllib.request.urlopen(req, timeout=settings.AIRTABLE_TIMEOUT, context=_SSL_CONTEXT) as resp:
            return json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            err = json.loads(body).get("error", body)
            if isinstance(err, dict):
                err = f"{err.get('type', '')}: {err.get('message', '')}".strip(": ")
        except ValueError:
            err = body
        hint = ""
        if exc.code in (403, 404):
            hint = (f" (check AIRTABLE_BASE_ID={settings.AIRTABLE_BASE_ID!r}, that the token can use this base, "
                    f"and that the table is named exactly '{settings.AIRTABLE_TABLE}')")
        raise AirtableError(f"HTTP {exc.code} {err}{hint}"[:300]) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise AirtableError(f"Could not reach Airtable: {getattr(exc, 'reason', exc)}"[:300]) from exc


def _find_existing(lead_id):
    """The Airtable row already made for this enquiry, if any (avoids a duplicate after a failed attempt)."""
    query = urllib.parse.urlencode({"filterByFormula": f"{{Website ID}}={int(lead_id)}", "maxRecords": 1})
    records = _request("GET", f"{_table_url()}?{query}").get("records", [])
    return records[0]["id"] if records else ""


def _mark(lead_id, **fields):
    # .update() on purpose: this bookkeeping must not change "updated_at" or start another send.
    Enquiry.objects.filter(pk=lead_id).update(**fields)


_push_lock = threading.Lock()  # one send at a time in this process, so an enquiry can never get two rows


def push(lead_id, look_up=False):
    """Create or update the Airtable row for one enquiry now. Never raises. Returns True on success.
    look_up=True first checks Airtable for a row made by an earlier, interrupted attempt (used for retries)."""
    if not is_configured():
        return False
    with _push_lock:
        lead = Enquiry.objects.select_related("assigned_to").filter(pk=lead_id).first()
        if lead is None:
            return False
        try:
            record_id = lead.airtable_id
            if not record_id and (look_up or lead.airtable_status == Enquiry.SyncStatus.FAILED):
                record_id = _find_existing(lead.pk)
            fields = build_fields(lead)
            # "typecast" lets Airtable add new dropdown options itself; it belongs at the top level only.
            if record_id:
                _request("PATCH", f"{_table_url()}/{record_id}", {"fields": fields, "typecast": True})
            else:
                created = _request("POST", _table_url(), {"records": [{"fields": fields}], "typecast": True})
                record_id = created["records"][0]["id"]
        except (AirtableError, KeyError, IndexError, ValueError) as exc:
            error = str(exc)[:300]
            log.warning("Airtable send failed for enquiry %s: %s", lead_id, error)
            _mark(lead_id, airtable_status=Enquiry.SyncStatus.FAILED, airtable_error=error)
            return False
        _mark(lead_id, airtable_id=record_id, airtable_status=Enquiry.SyncStatus.SENT, airtable_error="",
              airtable_synced_at=timezone.now())
        return True


# ---- Background sending ---------------------------------------------------------------------------------
_waiting = set()          # enquiry ids with a send already scheduled in this process
_waiting_lock = threading.Lock()


def _run(lead_id):
    try:
        if settings.AIRTABLE_DELAY:
            time.sleep(settings.AIRTABLE_DELAY)   # collect several quick changes into one update
        with _waiting_lock:
            _waiting.discard(lead_id)
        push(lead_id)
    except Exception:  # noqa: BLE001 - a background send must never crash anything
        log.exception("Airtable background send crashed for enquiry %s", lead_id)
    finally:
        connections.close_all()  # this thread has its own database connection


def _start(lead_id):
    threading.Thread(target=_run, args=(lead_id,), daemon=True).start()


def _schedule(lead_id):
    with _waiting_lock:
        if lead_id in _waiting:
            return          # a send is already on its way and will pick up the latest details
        _waiting.add(lead_id)
    _start(lead_id)


def queue(*lead_ids):
    """Send these enquiries to Airtable in the background once the current database change is saved."""
    if not is_configured():
        return False
    ids = {i for i in lead_ids if i}
    # "Sending" until it arrives, so sync_airtable picks it up if the server restarts before the send.
    Enquiry.objects.filter(pk__in=ids).update(airtable_status=Enquiry.SyncStatus.PENDING)
    for lead_id in ids:
        transaction.on_commit(lambda pk=lead_id: _schedule(pk))
    return True
