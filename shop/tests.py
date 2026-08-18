from django.test import TestCase
from django.urls import reverse


class DashboardAccessTests(TestCase):
    def test_dashboard_is_accessible_without_login(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
