import datetime

from django.contrib.auth import get_user_model
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from InventoryManager.models import DeviceReport, DeviceReportStatus, DeviceStatus

from .helpers import make_company, make_device, make_employee, make_lease

User = get_user_model()
TODAY = timezone.localdate()
DAY = datetime.timedelta(days=1)


class DeviceReportModelTests(TestCase):
    def make_report(self, device, employee):
        return DeviceReport.objects.create(
            device=device, reporter=employee, title="Pęknięty ekran", description="x"
        )

    def test_defaults_to_open_with_created_at(self):
        report = self.make_report(make_device(), make_employee())
        self.assertEqual(report.status, DeviceReportStatus.OPEN)
        self.assertIsNotNone(report.created_at)

    def test_device_with_report_cannot_be_deleted(self):
        device = make_device()
        self.make_report(device, make_employee())
        with self.assertRaises(ProtectedError):
            device.delete()

    def test_employee_with_report_cannot_be_deleted(self):
        employee = make_employee()
        self.make_report(make_device(), employee)
        with self.assertRaises(ProtectedError):
            employee.delete()


class ReportViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("jan", password="x")
        cls.emp = make_employee(account=cls.user)
        cls.other = make_employee()
        cls.device = make_device("Laptop Dell")
        make_lease(device=cls.device, employee=cls.emp)

    def setUp(self):
        self.client.force_login(self.user)

    def url(self, target=None):
        return reverse("report_device_problem", args=[(target or self.device).pk])

    def post(self, target=None, **data):
        data.setdefault("title", "Nie działa")
        data.setdefault("description", "Nie włącza się")
        return self.client.post(self.url(target), data)

    def assert_not_found_and_nothing_saved(self, response):
        self.assertEqual(response.status_code, 404)
        self.assertEqual(DeviceReport.objects.count(), 0)

    def test_get_shows_form(self):
        response = self.client.get(self.url())
        self.assertContains(response, "Zgłoś problem: Laptop Dell")
        self.assertContains(response, "Opis problemu")
        self.assertContains(response, "Wyślij zgłoszenie")
        self.assertContains(response, "Anuluj")

    def test_valid_post_creates_open_report_and_redirects_with_message(self):
        response = self.post()
        self.assertRedirects(
            response, reverse("my_devices"), fetch_redirect_response=False
        )
        report = DeviceReport.objects.get()
        self.assertEqual(report.device, self.device)
        self.assertEqual(report.reporter, self.emp)
        self.assertEqual(report.status, DeviceReportStatus.OPEN)
        follow = self.client.get(reverse("my_devices"))
        self.assertContains(follow, "Zgłoszono problem z urządzeniem „Laptop Dell”.")

    def test_missing_title_shows_error_and_saves_nothing(self):
        response = self.post(title="")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors["title"])
        self.assertEqual(DeviceReport.objects.count(), 0)

    def test_missing_description_shows_error_and_saves_nothing(self):
        response = self.post(description="")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors["description"])
        self.assertEqual(DeviceReport.objects.count(), 0)

    def test_other_employees_device_is_404(self):
        device = make_device()
        make_lease(device=device, employee=self.other)
        self.assert_not_found_and_nothing_saved(self.client.get(self.url(device)))
        self.assert_not_found_and_nothing_saved(self.post(device))

    def test_company_device_is_404(self):
        device = make_device()
        make_lease(device=device, company=make_company())
        self.assert_not_found_and_nothing_saved(self.post(device))

    def test_past_and_future_lease_is_404(self):
        past = make_device()
        make_lease(
            device=past, employee=self.emp, start=TODAY - 5 * DAY, end=TODAY - DAY
        )
        future = make_device()
        make_lease(
            device=future, employee=self.emp, start=TODAY + DAY, end=TODAY + 5 * DAY
        )
        self.assert_not_found_and_nothing_saved(self.post(past))
        self.assert_not_found_and_nothing_saved(self.post(future))

    def test_unknown_device_is_404(self):
        response = self.client.post(
            reverse("report_device_problem", args=[999999]),
            {"title": "a", "description": "b"},
        )
        self.assert_not_found_and_nothing_saved(response)

    def test_account_without_employee_is_404(self):
        self.client.force_login(User.objects.create_user("bez", password="x"))
        self.assert_not_found_and_nothing_saved(self.post())

    def test_anonymous_redirected_to_login(self):
        self.client.logout()
        url = self.url()
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")
        self.assertEqual(self.post().status_code, 302)
        self.assertEqual(DeviceReport.objects.count(), 0)

    def test_posted_device_reporter_and_status_are_ignored(self):
        other_device = make_device()
        self.post(
            **{
                "device": other_device.pk,
                "reporter": self.other.pk,
                "status": DeviceReportStatus.CLOSED,
            }
        )
        report = DeviceReport.objects.get()
        self.assertEqual(report.device, self.device)
        self.assertEqual(report.reporter, self.emp)
        self.assertEqual(report.status, DeviceReportStatus.OPEN)

    def test_device_status_unchanged(self):
        self.post()
        self.device.refresh_from_db()
        self.assertEqual(self.device.status, DeviceStatus.AVAILABLE)

    def test_my_devices_links_to_report_form(self):
        response = self.client.get(reverse("my_devices"))
        self.assertContains(response, "Zgłoś problem")
        self.assertContains(response, f'href="{self.url()}"')


class DeviceReportAdminTests(TestCase):
    def test_changelist_ok_for_superuser(self):
        admin = User.objects.create_superuser("root", password="x")
        self.client.force_login(admin)
        DeviceReport.objects.create(
            device=make_device(), reporter=make_employee(), title="t", description="d"
        )
        response = self.client.get(
            reverse("admin:InventoryManager_devicereport_changelist")
        )
        self.assertEqual(response.status_code, 200)
