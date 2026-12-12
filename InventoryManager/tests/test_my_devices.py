import datetime

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from InventoryManager.access import employee_for
from InventoryManager.models import Device, DeviceReport, DeviceReportStatus

from .helpers import make_category, make_company, make_device, make_employee, make_lease

User = get_user_model()
TODAY = timezone.localdate()
DAY = datetime.timedelta(days=1)


class EmployeeForTests(TestCase):
    def test_returns_linked_employee(self):
        user = User.objects.create_user("jan", password="x")
        employee = make_employee(account=user)
        self.assertEqual(employee_for(user), employee)

    def test_none_for_unlinked_account(self):
        user = User.objects.create_user("jan", password="x")
        self.assertIsNone(employee_for(user))

    def test_none_for_anonymous_without_query(self):
        with self.assertNumQueries(0):
            self.assertIsNone(employee_for(AnonymousUser()))


class LeasedToTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.emp = make_employee()
        cls.other = make_employee()

    def leased(self, **kwargs):
        return list(Device.objects.leased_to(self.emp, **kwargs))

    def test_lease_covering_today(self):
        lease = make_lease(employee=self.emp)
        self.assertEqual(self.leased(), [lease.device])

    def test_first_and_last_day_included(self):
        first = make_lease(employee=self.emp, start=TODAY, end=TODAY + DAY)
        last = make_lease(employee=self.emp, start=TODAY - DAY, end=TODAY)
        self.assertCountEqual(self.leased(), [first.device, last.device])

    def test_past_and_future_leases_excluded(self):
        make_lease(employee=self.emp, start=TODAY - 5 * DAY, end=TODAY - DAY)
        make_lease(employee=self.emp, start=TODAY + DAY, end=TODAY + 5 * DAY)
        self.assertEqual(self.leased(), [])

    def test_other_employee_excluded(self):
        make_lease(employee=self.other)
        self.assertEqual(self.leased(), [])

    def test_company_lease_excluded(self):
        make_lease(company=make_company())
        self.assertEqual(self.leased(), [])

    def test_overlapping_leases_return_device_once(self):
        device = make_device()
        make_lease(device=device, employee=self.emp)
        make_lease(device=device, employee=self.emp)
        self.assertEqual(self.leased(), [device])

    def test_past_plus_future_lease_of_same_device_gives_nothing(self):
        device = make_device()
        make_lease(
            device=device, employee=self.emp, start=TODAY - 5 * DAY, end=TODAY - DAY
        )
        make_lease(
            device=device, employee=self.emp, start=TODAY + DAY, end=TODAY + 5 * DAY
        )
        self.assertEqual(self.leased(), [])

    def test_none_employee_gives_empty_queryset(self):
        make_lease(employee=self.emp)
        self.assertEqual(list(Device.objects.leased_to(None)), [])

    def test_other_day_parameter(self):
        make_lease(employee=self.emp, start=TODAY + 10 * DAY, end=TODAY + 20 * DAY)
        self.assertEqual(self.leased(), [])
        self.assertEqual(len(self.leased(on=TODAY + 15 * DAY)), 1)


class MyDevicesViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("jan", password="x")
        cls.emp = make_employee(account=cls.user)
        cls.other = make_employee()

    def setUp(self):
        self.client.force_login(self.user)

    def get(self):
        return self.client.get(reverse("my_devices"))

    def test_anonymous_redirected_to_login(self):
        self.client.logout()
        url = reverse("my_devices")
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_own_device_visible_with_details(self):
        category = make_category("Laptopy")
        device = make_device("Zeta", category=category)
        make_lease(device=device, employee=self.emp, title="Praca zdalna")
        response = self.get()
        self.assertContains(response, "Zeta")
        self.assertContains(response, "Laptopy")
        self.assertContains(response, "Praca zdalna")
        self.assertContains(response, reverse("device_detail", args=[device.pk]))

    def test_others_company_and_past_not_visible(self):
        make_lease(device=make_device("Cudze"), employee=self.other)
        make_lease(device=make_device("Firmowe"), company=make_company())
        make_lease(
            device=make_device("Dawne"),
            employee=self.emp,
            start=TODAY - 5 * DAY,
            end=TODAY - DAY,
        )
        response = self.get()
        for name in ("Cudze", "Firmowe", "Dawne"):
            self.assertNotContains(response, name)
        self.assertContains(response, "Nie masz obecnie przydzielonego sprzętu.")

    def test_device_listed_once_with_overlapping_leases(self):
        device = make_device("Jedno")
        make_lease(device=device, employee=self.emp)
        make_lease(device=device, employee=self.emp)
        self.assertContains(
            self.get(),
            f'href="{reverse("device_detail", args=[device.pk])}"',
            count=1,
        )

    def test_sorted_by_name_case_insensitive(self):
        for name in ("beta", "Alfa", "Gamma"):
            make_lease(device=make_device(name), employee=self.emp)
        content = self.get().content.decode()
        self.assertLess(content.index("Alfa"), content.index("beta"))
        self.assertLess(content.index("beta"), content.index("Gamma"))

    def test_status_not_shown(self):
        make_lease(device=make_device("Status", status="BROKEN"), employee=self.emp)
        response = self.get()
        self.assertNotContains(response, "BROKEN")
        self.assertNotContains(response, "Status:")

    def test_account_without_employee_message(self):
        user = User.objects.create_user("bez", password="x")
        self.client.force_login(user)
        self.assertContains(
            self.get(),
            "Twoje konto nie jest powiązane z pracownikiem. "
            "Skontaktuj się z administratorem.",
        )


class NavigationTests(TestCase):
    def test_admin_sees_my_devices_before_categories_and_users(self):
        admin = User.objects.create_user("admin", password="x", is_staff=True)
        self.client.force_login(admin)
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Mój sprzęt")
        self.assertContains(response, "Kategorie")
        self.assertContains(response, "Użytkownicy")
        content = response.content.decode()
        self.assertLess(content.index("Mój sprzęt"), content.index("Kategorie"))

    def test_regular_user_sees_my_devices_without_admin_links(self):
        user = User.objects.create_user("jan", password="x")
        self.client.force_login(user)
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Mój sprzęt")
        self.assertContains(response, "Urządzenia")
        self.assertNotContains(response, reverse("category_list"))
        self.assertNotContains(response, reverse("user_list"))

    def test_link_not_visible_on_login_page(self):
        response = self.client.get(reverse("login"))
        self.assertNotContains(response, "Mój sprzęt")


class OpenReportCountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("jan", password="x")
        cls.emp = make_employee(account=cls.user)
        cls.other = make_employee()

    def setUp(self):
        self.client.force_login(self.user)

    def report(self, device, employee, status=DeviceReportStatus.OPEN):
        return DeviceReport.objects.create(
            device=device,
            reporter=employee,
            title="t",
            description="d",
            status=status,
        )

    def test_counts_only_own_open_reports(self):
        device = make_device("Laptop")
        make_lease(device=device, employee=self.emp)
        self.report(device, self.emp)
        self.report(device, self.emp)
        self.report(device, self.emp, DeviceReportStatus.CLOSED)
        self.report(device, self.other)
        response = self.client.get(reverse("my_devices"))
        self.assertContains(response, "<td>2</td>", html=True)
        self.assertNotContains(response, "<td>—</td>", html=True)

    def test_dash_when_no_open_reports(self):
        device = make_device("Laptop")
        make_lease(device=device, employee=self.emp)
        self.report(device, self.emp, DeviceReportStatus.CLOSED)
        self.report(device, self.other)
        response = self.client.get(reverse("my_devices"))
        self.assertContains(response, "Otwarte zgłoszenia")
        self.assertContains(response, "<td>—</td>", html=True)

    def test_query_count_independent_of_device_count(self):
        def make_devices(n):
            for _ in range(n):
                device = make_device()
                make_lease(device=device, employee=self.emp)
                self.report(device, self.emp)

        make_devices(1)
        with CaptureQueriesContext(connection) as one:
            self.client.get(reverse("my_devices"))
        make_devices(2)
        with CaptureQueriesContext(connection) as three:
            self.client.get(reverse("my_devices"))
        self.assertEqual(len(one), len(three))
