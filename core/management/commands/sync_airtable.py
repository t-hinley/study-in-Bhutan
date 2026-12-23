"""Bring the Airtable copy up to date: send enquiries that failed, got stuck sending, were never sent
(for example saved before Airtable was set up), or changed since they were last sent.

Run:  python manage.py sync_airtable          (only what needs sending)
      python manage.py sync_airtable --all    (resend every enquiry, e.g. after renaming Airtable columns)
Schedule it every 15 minutes so failed sends are retried automatically.
"""
import time
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db.models import F, Q
from django.utils import timezone

from core import airtable
from core.models import Enquiry


class Command(BaseCommand):
    help = "Send enquiries that are missing or out of date in Airtable."

    def add_arguments(self, parser):
        parser.add_argument("--all", action="store_true", help="Resend every enquiry, not only those that need it.")

    def handle(self, *args, **opts):
        if not airtable.is_configured():
            raise CommandError("Airtable is not set up: add AIRTABLE_TOKEN and AIRTABLE_BASE_ID to .env.")
        leads = Enquiry.objects.all()
        if not opts["all"]:
            stale = timezone.now() - timedelta(minutes=5)
            leads = leads.filter(
                Q(airtable_status__in=[Enquiry.SyncStatus.FAILED, Enquiry.SyncStatus.OFF])
                | Q(airtable_status=Enquiry.SyncStatus.PENDING, updated_at__lt=stale)
                | Q(airtable_status=Enquiry.SyncStatus.SENT, updated_at__gt=F("airtable_synced_at"))
            )
        sent = failed = 0
        for pk in leads.order_by("id").values_list("id", flat=True):
            if airtable.push(pk, look_up=True):
                sent += 1
            else:
                failed += 1
                lead = Enquiry.objects.get(pk=pk)
                self.stderr.write(f"Enquiry {pk}: {lead.airtable_error}")
            time.sleep(0.25)  # Airtable allows 5 requests per second per base
        self.stdout.write(f"Sent {sent}, failed {failed}.")
        if failed:
            raise CommandError(f"{failed} enquiry(s) could not be sent.")
