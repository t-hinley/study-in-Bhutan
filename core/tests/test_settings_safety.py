import os
import subprocess
import sys
from pathlib import Path
from unittest import skipIf

from django.test import SimpleTestCase

BASE = Path(__file__).resolve().parents[2]
SHOW = "from django.conf import settings; print(settings.DEBUG, settings.ADMIN_TWO_FACTOR)"


def run(env):
    """Load the settings in a fresh Python, the way the live server does (no .env file, only these variables)."""
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("DJANGO_", "ADMIN_TWO_FACTOR"))}
    clean.update(env, DJANGO_SETTINGS_MODULE="config.settings")
    return subprocess.run([sys.executable, "-c", "import django; django.setup(); " + SHOW], cwd=BASE, env=clean,
                          capture_output=True, text=True)


class LiveModeIsTheDefaultTests(SimpleTestCase):
    @skipIf((BASE / ".env").exists(), "a .env file fills in the missing settings")
    def test_missing_debug_line_means_live_mode(self):
        r = run({"DJANGO_SECRET_KEY": "a-real-secret-key-for-this-test-only-1234567890"})
        self.assertEqual(r.stdout.strip(), "False True")  # debug off, two-step on

    @skipIf((BASE / ".env").exists(), "a .env file fills in the missing settings")
    def test_live_mode_refuses_the_development_key(self):
        r = run({})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", r.stderr)

    def test_debug_only_when_asked(self):
        self.assertEqual(run({"DJANGO_DEBUG": "True"}).stdout.strip(), "True False")
