"""Airtable copy of enquiries (core/airtable.py). A fake Airtable stands in for the real one and checks each request
has the shape the real Airtable API accepts (copied from SD Education's test_airtable.py)."""
import io
import json
import urllib.error
from unittest import mock

from django.contrib.auth.models import Permission, User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from core import airtable
from core.models import Enquiry

STATIC = {"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
          "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
ON = dict(AIRTABLE_TOKEN="pat_test", AIRTABLE_BASE_ID="appTEST0000000000", AIRTABLE_TABLE="Study in Bhutan enquiries",
          AIRTABLE_DELAY=0, STORAGES=STATIC)
PERSON = {"full_name": "Pema Lhamo", "email": "pema@example.com", "residence": "AU", "phone": "0412 111 111",
          "citizenship": "IN", "message": "Engineering in July", "website": ""}
PW = "a-long-password-123"


def make_enquiry(**extra):
    data = {"full_name": "Pema Lhamo", "email": "pema@example.com", "residence": "AU", "phone": "+61412111111",
            "citizenship": "India", "message": "Engineering in July", **extra}
    return Enquiry.objects.create(**data)


class FakeAirtable:
    def __init__(self, fail=False, existing=None):
        self.calls, self.fail, self.existing, self.n = [], fail, existing, 0

    def __call__(self, req, timeout=None, context=None):
        body = json.loads(req.data.decode()) if req.data else None
        self.calls.append((req.get_method(), req.full_url, body, req.headers.get("Authorization")))
        # Same request rules as the real Airtable API
        if req.get_method() == "POST":
            assert set(body) <= {"records", "typecast"}, body.keys()
            for rec in body["records"]:
                assert set(rec) == {"fields"}, f"a record may only contain 'fields', got {set(rec)}"
        if req.get_method() == "PATCH":
            assert set(body) <= {"fields", "typecast"}, body.keys()
        if self.fail:
            raise urllib.error.HTTPError(req.full_url, 422, "Unprocessable", {}, io.BytesIO(
                b'{"error":{"type":"UNKNOWN_FIELD_NAME","message":"Unknown field name: \\"Mobile\\""}}'))
        if req.get_method() == "GET":
            out = {"records": [{"id": self.existing}] if self.existing else []}
        elif req.get_method() == "POST":
            self.n += 1
            out = {"records": [{"id": f"rec{self.n:03d}"}]}
        else:
            out = {"id": req.full_url.rsplit("/", 1)[-1]}
        resp = mock.MagicMock()
        resp.__enter__.return_value.read.return_value = json.dumps(out).encode()
        return resp

    def methods(self):
        return [c[0] for c in self.calls]


@override_settings(**ON)
class AirtableTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.fake = FakeAirtable()
        p1 = mock.patch("urllib.request.urlopen", self.fake)
        p2 = mock.patch("core.airtable._start", side_effect=airtable._run)  # send straight away, not in a thread
        p1.start(), p2.start()
        self.addCleanup(p1.stop), self.addCleanup(p2.stop)
        airtable._waiting.clear()
        self.staff = User.objects.create_user("coun", "c@example.com", PW, is_staff=True,
                                              first_name="Karma", last_name="Dorji")
        self.staff.user_permissions.set(Permission.objects.filter(codename__in=["view_enquiry", "change_enquiry"]))

    def submit(self, **extra):
        """An enquiry saved as the old website form did (the form was removed in December 2026; enquiries already
        received still change in the admin and still go to Airtable)."""
        with self.captureOnCommitCallbacks(execute=True):
            make_enquiry(**extra)
        return Enquiry.objects.get(email=PERSON["email"])

    def test_enquiry_form_creates_one_airtable_row(self):
        e = self.submit()
        self.assertEqual(self.fake.methods(), ["POST"])
        method, url, body, auth = self.fake.calls[0]
        self.assertEqual(url, "https://api.airtable.com/v0/appTEST0000000000/Study%20in%20Bhutan%20enquiries")
        self.assertEqual(auth, "Bearer pat_test")
        self.assertTrue(body["typecast"])
        f = body["records"][0]["fields"]
        self.assertEqual(set(f), set(airtable.COLUMNS))
        self.assertEqual(f["Name"], "Pema Lhamo")
        self.assertEqual(f["Mobile"], "+61412111111")
        self.assertEqual(f["Stage"], "New")
        self.assertEqual(f["Website ID"], e.pk)
        e.refresh_from_db()
        self.assertEqual((e.airtable_status, e.airtable_id), (Enquiry.SyncStatus.SENT, "rec001"))

    def test_staff_notes_and_handover_notes_never_go(self):
        e = self.submit()
        n = len(self.fake.calls)
        with self.captureOnCommitCallbacks(execute=True):
            e.staff_notes, e.handover_note = "Private", "Also private"
            e.save(update_fields=["staff_notes", "handover_note", "updated_at"])
        self.assertEqual(len(self.fake.calls), n)  # nothing Airtable shows changed
        self.assertNotIn("Private", json.dumps([c[2] for c in self.fake.calls]))

    def test_quick_changes_are_sent_once(self):
        e = Enquiry.objects.create(full_name="A", email="a@example.com", phone="1", citizenship="India")
        with mock.patch("core.airtable._start") as start, self.captureOnCommitCallbacks(execute=True):
            airtable.queue(e.pk)          # e.g. the enquiry is saved ...
            airtable.queue(e.pk)          # ... and straight away taken on by a counsellor
        start.assert_called_once_with(e.pk)
        airtable._run(e.pk)
        self.assertNotIn(e.pk, airtable._waiting)

    def test_counsellor_stage_change_updates_the_same_row_with_counsellor(self):
        e = self.submit()
        self.client.force_login(self.staff)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("admin:core_enquiry_change", args=[e.pk]),
                             {"status": "contacted", "assigned_to": "", "staff_notes": ""})
        method, url, body, _ = self.fake.calls[-1]
        self.assertEqual(method, "PATCH")
        self.assertTrue(url.endswith("/rec001"))
        self.assertEqual(body["fields"]["Stage"], "Contacted")
        self.assertEqual(body["fields"]["Counsellor"], "Karma Dorji")  # took it on with the stage change

    def test_take_on_button_updates_counsellor(self):
        e = self.submit()
        self.client.force_login(self.staff)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("admin:core_enquiry_handover", args=[e.pk]), {"action": "take"})
        self.assertEqual(self.fake.calls[-1][2]["fields"]["Counsellor"], "Karma Dorji")

    def test_failure_never_breaks_the_form_and_is_recorded(self):
        self.fake.fail = True
        e = self.submit()  # the student still gets the normal thank-you page
        e.refresh_from_db()
        self.assertEqual(e.airtable_status, Enquiry.SyncStatus.FAILED)
        self.assertIn("UNKNOWN_FIELD_NAME", e.airtable_error)

    def test_not_found_explains_what_to_check(self):
        def not_found(req, timeout=None, context=None):
            raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b'{"error":"NOT_FOUND"}'))
        with mock.patch("urllib.request.urlopen", not_found):
            e = self.submit()
        e.refresh_from_db()
        self.assertIn("appTEST0000000000", e.airtable_error)
        self.assertIn("'Study in Bhutan enquiries'", e.airtable_error)

    def test_retry_reuses_existing_row(self):
        self.fake.fail = True
        e = self.submit()
        fake = FakeAirtable(existing="recEXISTING")
        with mock.patch("urllib.request.urlopen", fake), mock.patch("core.management.commands.sync_airtable.time.sleep"):
            call_command("sync_airtable", stdout=io.StringIO())
        self.assertEqual(fake.methods(), ["GET", "PATCH"])
        e.refresh_from_db()
        self.assertEqual((e.airtable_status, e.airtable_id), (Enquiry.SyncStatus.SENT, "recEXISTING"))

    def test_sync_command_sends_unsent_and_changed_only(self):
        sent = self.submit()                                            # already in Airtable
        old = Enquiry.objects.create(full_name="Old", email="o@example.com", phone="1", citizenship="India")
        Enquiry.objects.filter(pk=old.pk).update(airtable_status=Enquiry.SyncStatus.OFF)  # saved before Airtable was on
        self.fake.calls.clear()
        out = io.StringIO()
        with mock.patch("core.management.commands.sync_airtable.time.sleep"):
            call_command("sync_airtable", stdout=out)
        writes = [c for c in self.fake.calls if c[0] in ("POST", "PATCH")]
        self.assertEqual([c[2]["records"][0]["fields"]["Name"] for c in writes], ["Old"])
        self.assertIn("Sent 1, failed 0", out.getvalue())
        # Changed after it was sent, by a bulk update that skips the save hook: the command catches it.
        sent.refresh_from_db()
        Enquiry.objects.filter(pk=sent.pk).update(status=Enquiry.ENROLLED,
                                                  updated_at=sent.airtable_synced_at.replace(year=2099))
        self.fake.calls.clear()
        with mock.patch("core.management.commands.sync_airtable.time.sleep"):
            call_command("sync_airtable", stdout=io.StringIO())
        self.assertEqual(self.fake.methods(), ["PATCH"])
        self.assertEqual(self.fake.calls[0][2]["fields"]["Stage"], "Enrolled")

    def test_admin_card_filter_line_and_resend_action(self):
        self.fake.fail = True
        e = self.submit()
        boss = User.objects.create_superuser("boss", "b@example.com", PW)
        self.client.force_login(boss)
        self.assertContains(self.client.get(reverse("admin:index")), "Airtable failures")
        r = self.client.get(reverse("admin:core_enquiry_changelist") + "?airtable_status__exact=failed")
        self.assertContains(r, "Pema Lhamo")
        self.assertContains(self.client.get(reverse("admin:core_enquiry_change", args=[e.pk])), "UNKNOWN_FIELD_NAME")
        self.fake.fail = False
        self.client.post(reverse("admin:core_enquiry_changelist"),
                         {"action": "send_to_airtable", "_selected_action": [e.pk]})
        e.refresh_from_db()
        self.assertEqual(e.airtable_status, Enquiry.SyncStatus.SENT)

    def test_counsellors_see_no_airtable_details(self):
        self.fake.fail = True
        e = self.submit()
        self.client.force_login(self.staff)
        self.assertNotContains(self.client.get(reverse("admin:core_enquiry_change", args=[e.pk])), "UNKNOWN_FIELD_NAME")
        self.assertNotContains(self.client.get(reverse("admin:index")), "Airtable failures")

    def test_pasted_airtable_address_is_accepted_as_base_id(self):
        import os
        import subprocess
        import sys
        env = {**os.environ, "DJANGO_DEBUG": "True",
               "AIRTABLE_BASE_ID": "https://airtable.com/appFFu8Bde2FoW7ya/tblX/viwY?blocks=hide"}
        out = subprocess.run([sys.executable, "-c", "import os;os.environ['DJANGO_SETTINGS_MODULE']="
                              "'config.settings';from django.conf import settings;print(settings.AIRTABLE_BASE_ID)"],
                             env=env, capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(out, "appFFu8Bde2FoW7ya")


@override_settings(STORAGES=STATIC)
class AirtableOffTests(TestCase):
    def test_off_by_default_in_tests_and_nothing_is_sent(self):
        from django.core.cache import cache
        cache.clear()
        with mock.patch("core.airtable._request") as request, self.captureOnCommitCallbacks(execute=True):
            make_enquiry()
        request.assert_not_called()
        self.assertEqual(Enquiry.objects.get().airtable_status, Enquiry.SyncStatus.OFF)
        with self.assertRaises(CommandError):
            call_command("sync_airtable")
