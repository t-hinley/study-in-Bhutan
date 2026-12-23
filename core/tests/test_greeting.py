from django.contrib.auth.models import User
from django.test import TestCase

from core.templatetags.greeting import greeting_for


class GreetingTests(TestCase):
    def test_hours(self):
        for hour, text in [(0, "Good evening"), (4, "Good evening"), (5, "Good morning"), (11, "Good morning"),
                           (12, "Good afternoon"), (16, "Good afternoon"), (17, "Good evening"), (23, "Good evening")]:
            self.assertEqual(greeting_for(hour), text, hour)

    def test_admin_header_greets_by_time_of_day(self):
        u = User.objects.create_superuser("greet", "greet@example.com", "a-long-password-123", first_name="Pema")
        self.client.force_login(u)
        r = self.client.get("/admin/")
        self.assertNotContains(r, "Welcome back")
        self.assertRegex(r.content.decode(), r'<span data-greet>Good (morning|afternoon|evening)</span>, Pema')
