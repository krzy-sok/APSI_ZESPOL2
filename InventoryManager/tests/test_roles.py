import datetime

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.db import connection
from django.db.models import ProtectedError
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from InventoryManager.access import is_admin
from InventoryManager.models import Category, Device, DeviceReport
from InventoryManager.tests.helpers import (
    make_category,
    make_company,
    make_device,
    make_employee,
    make_lease,
)

User = get_user_model()
TODAY = timezone.localdate()
DAY = datetime.timedelta(days=1)


class RoleHelperTests(TestCase):
    def test_is_admin_distinguishes_roles(self):
        self.assertFalse(is_admin(None))
        self.assertFalse(is_admin(AnonymousUser()))
        self.assertFalse(is_admin(User.objects.create_user("regular", password="x")))
        self.assertTrue(
            is_admin(User.objects.create_user("staff", password="x", is_staff=True))
        )
        self.assertTrue(is_admin(User.objects.create_superuser("root", password="x")))


class DeviceVisibilityQuerySetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user("admin", password="x", is_staff=True)
        cls.superuser = User.objects.create_superuser("root", password="x")
        cls.user = User.objects.create_user("jan", password="x")
        cls.unlinked_user = User.objects.create_user("bez", password="x")
        cls.emp = make_employee(name="Jan Kowalski", account=cls.user)
        cls.other_emp = make_employee(name="Anna Nowak")

        cls.leased_only = make_device("Laptop leased")
        make_lease(device=cls.leased_only, employee=cls.emp)

        cls.responsible_only = make_device(
            "Serwer odpowiedzialny", responsible_employee=cls.emp
        )
        cls.both = make_device("Telefon oba", responsible_employee=cls.emp)
        make_lease(device=cls.both, employee=cls.emp)
        make_lease(device=cls.both, employee=cls.emp)

        cls.past_lease = make_device("Dawny laptop")
        make_lease(
            device=cls.past_lease,
            employee=cls.emp,
            start=TODAY - 5 * DAY,
            end=TODAY - DAY,
        )
        cls.future_lease = make_device("Przyszły laptop")
        make_lease(
            device=cls.future_lease,
            employee=cls.emp,
            start=TODAY + DAY,
            end=TODAY + 5 * DAY,
        )
        cls.other_leased = make_device("Cudzy przydział")
        make_lease(device=cls.other_leased, employee=cls.other_emp)

        cls.other_responsible = make_device(
            "Cudza odpowiedzialność", responsible_employee=cls.other_emp
        )
        cls.company_leased = make_device("Firmowy")
        make_lease(device=cls.company_leased, company=make_company())
        cls.unassigned = make_device("Wolny")

    def test_assigned_to_returns_active_lease_and_responsible_deduplicated(self):
        result = list(Device.objects.assigned_to(self.emp))
        self.assertCountEqual(
            result, [self.leased_only, self.responsible_only, self.both]
        )
        self.assertEqual(len(result), 3)

    def test_assigned_to_past_plus_future_lease_does_not_match(self):
        device = make_device("Rozdzielony")
        make_lease(
            device=device, employee=self.emp, start=TODAY - 5 * DAY, end=TODAY - DAY
        )
        make_lease(
            device=device, employee=self.emp, start=TODAY + DAY, end=TODAY + 5 * DAY
        )
        self.assertNotIn(device, Device.objects.assigned_to(self.emp))

    def test_visible_to_regular_user_only_returns_assigned_devices(self):
        self.assertCountEqual(
            Device.objects.visible_to(self.user),
            [self.leased_only, self.responsible_only, self.both],
        )

    def test_visible_to_unlinked_and_anonymous_returns_none(self):
        self.assertEqual(list(Device.objects.visible_to(self.unlinked_user)), [])
        self.assertEqual(list(Device.objects.visible_to(AnonymousUser())), [])
        self.assertEqual(list(Device.objects.visible_to(None)), [])

    def test_visible_to_admin_and_superuser_returns_all_devices(self):
        all_devices = list(Device.objects.all())
        self.assertCountEqual(Device.objects.visible_to(self.admin), all_devices)
        self.assertCountEqual(Device.objects.visible_to(self.superuser), all_devices)

    def test_responsible_employee_is_protected_from_deletion(self):
        with self.assertRaises(ProtectedError):
            self.emp.delete()


class RoleAccessControlTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user("admin", password="x", is_staff=True)
        cls.user = User.objects.create_user("jan", password="x")
        cls.unlinked = User.objects.create_user("bez", password="x")
        cls.emp = make_employee(name="Jan Kowalski", account=cls.user)
        cls.other_emp = make_employee(name="Anna Nowak")

        cls.cat_laptops = make_category("Laptopy")
        cls.cat_cars = make_category("Samochody")

        cls.leased_device = make_device("Laptop Jana", category=cls.cat_laptops)
        make_lease(device=cls.leased_device, employee=cls.emp, title="Praca biurowa")

        cls.responsible_device = make_device(
            "Rzutnik Sali A",
            category=cls.cat_laptops,
            responsible_employee=cls.emp,
        )
        cls.both_device = make_device(
            "Telefon Służbowy",
            category=cls.cat_laptops,
            responsible_employee=cls.emp,
        )
        make_lease(device=cls.both_device, employee=cls.emp, title="Telefon")

        cls.other_device = make_device(
            "Auto Anny",
            category=cls.cat_cars,
            responsible_employee=cls.other_emp,
        )
        make_lease(device=cls.other_device, employee=cls.other_emp)

        cls.hidden_component = make_device("Bateria wewnętrzna", category=cls.cat_cars)
        cls.leased_device.components.add(cls.hidden_component)
        cls.other_device.components.add(cls.responsible_device)

    def test_regular_user_forbidden_from_all_admin_only_endpoints(self):
        self.client.force_login(self.user)
        admin_urls = [
            reverse("category_list"),
            reverse("category_create"),
            reverse("category_update", args=[self.cat_laptops.pk]),
            reverse("category_delete", args=[self.cat_laptops.pk]),
            reverse("device_create"),
            reverse("device_update", args=[self.leased_device.pk]),
            reverse("device_delete", args=[self.leased_device.pk]),
            reverse("user_list"),
            reverse("user_create"),
            reverse("user_update", args=[self.user.pk]),
            "/schema-viewer/",
            "/schema-viewer/schema/",
        ]
        for url in admin_urls:
            for method in (self.client.get, self.client.post):
                with self.subTest(url=url, method=method.__name__):
                    response = method(url)
                    self.assertEqual(response.status_code, 403)
        self.assertEqual(Category.objects.count(), 2)
        self.assertEqual(Device.objects.count(), 5)

    def test_regular_user_device_list_is_scoped_and_read_only(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("device_list"))
        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(
            list(response.context["devices"]),
            [self.leased_device, self.responsible_device, self.both_device],
        )
        self.assertContains(response, self.leased_device.name)
        self.assertContains(response, self.responsible_device.name)
        self.assertNotContains(response, self.other_device.name)
        self.assertNotContains(response, reverse("device_create"))
        self.assertNotContains(
            response, reverse("device_update", args=[self.leased_device.pk])
        )
        self.assertNotContains(
            response, reverse("device_delete", args=[self.leased_device.pk])
        )
        # Non-visible component is rendered without a broken link to its detail page
        self.assertContains(response, self.hidden_component.name)
        self.assertNotContains(
            response, reverse("device_detail", args=[self.hidden_component.pk])
        )
        # Category filter only exposes categories of visible devices
        category_choices = list(
            response.context["filter_form"].fields["category"].queryset
        )
        self.assertEqual(category_choices, [self.cat_laptops])

    def test_regular_user_search_on_device_list_cannot_discover_others_devices(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("device_list"), {"q": "Auto Anny"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["devices"]), [])
        self.assertContains(response, "Brak urządzeń pasujących do podanych kryteriów.")

    def test_unlinked_regular_user_sees_no_devices(self):
        self.client.force_login(self.unlinked)
        response = self.client.get(reverse("device_list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["devices"]), [])
        self.assertContains(response, "Nie masz przypisanych żadnych urządzeń.")

    def test_regular_user_device_detail_permissions_and_read_only_ui(self):
        self.client.force_login(self.user)
        for own_device in (self.leased_device, self.responsible_device):
            with self.subTest(device=own_device.name):
                response = self.client.get(
                    reverse("device_detail", args=[own_device.pk])
                )
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, own_device.name)
                self.assertContains(
                    response, reverse("report_device_problem", args=[own_device.pk])
                )
                self.assertNotContains(
                    response, reverse("device_update", args=[own_device.pk])
                )
                self.assertNotContains(
                    response, reverse("device_delete", args=[own_device.pk])
                )

        # Hidden parent device is not leaked on detail page
        responsible_detail = self.client.get(
            reverse("device_detail", args=[self.responsible_device.pk])
        )
        self.assertEqual(list(responsible_detail.context["parent_devices"]), [])
        self.assertNotContains(responsible_detail, self.other_device.name)
        self.assertContains(responsible_detail, "Osoba odpowiedzialna: Jan Kowalski")

        # Unrelated device returns 404 (does not leak existence)
        for forbidden_device in (self.other_device, self.hidden_component):
            with self.subTest(forbidden=forbidden_device.name):
                response = self.client.get(
                    reverse("device_detail", args=[forbidden_device.pk])
                )
                self.assertEqual(response.status_code, 404)

    def test_unlinked_regular_user_gets_404_on_any_device_detail(self):
        self.client.force_login(self.unlinked)
        response = self.client.get(
            reverse("device_detail", args=[self.leased_device.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_my_devices_shows_leased_responsible_and_deduplicated_both(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("my_devices"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.leased_device.name)
        self.assertContains(response, self.responsible_device.name)
        self.assertContains(response, self.both_device.name)
        self.assertContains(response, "Użytkownik")
        self.assertContains(response, "Odpowiedzialny")
        self.assertContains(response, "Użytkownik i odpowiedzialny")
        self.assertNotContains(response, self.other_device.name)
        self.assertContains(
            response,
            f'href="{reverse("device_detail", args=[self.both_device.pk])}"',
            count=1,
        )

    def test_my_devices_query_count_stays_constant_with_responsible_devices(self):
        user = User.objects.create_user("perf", password="x")
        emp = make_employee(account=user)
        self.client.force_login(user)

        make_device("Resp 1", responsible_employee=emp)
        with CaptureQueriesContext(connection) as one:
            self.client.get(reverse("my_devices"))

        make_device("Resp 2", responsible_employee=emp)
        make_device("Resp 3", responsible_employee=emp)
        with CaptureQueriesContext(connection) as three:
            self.client.get(reverse("my_devices"))

        self.assertEqual(len(one), len(three))

    def test_responsible_employee_can_report_problem_without_lease(self):
        self.client.force_login(self.user)
        url = reverse("report_device_problem", args=[self.responsible_device.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(
            url, {"title": "Spalona lampa", "description": "Rzutnik nie świeci"}
        )
        self.assertRedirects(response, reverse("my_devices"))
        report = DeviceReport.objects.get(device=self.responsible_device)
        self.assertEqual(report.reporter, self.emp)

    def test_admin_can_assign_and_clear_responsible_employee_on_device(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("device_create"),
            {
                "name": "Nowy serwer",
                "category": self.cat_laptops.pk,
                "template": self.leased_device.template_id,
                "responsible_employee": self.emp.pk,
            },
        )
        device = Device.objects.get(name="Nowy serwer")
        self.assertRedirects(response, reverse("device_detail", args=[device.pk]))
        self.assertEqual(device.responsible_employee, self.emp)

        response = self.client.post(
            reverse("device_update", args=[device.pk]),
            {
                "name": "Nowy serwer",
                "category": self.cat_laptops.pk,
                "template": device.template_id,
                "responsible_employee": "",
            },
        )
        self.assertRedirects(response, reverse("device_detail", args=[device.pk]))
        device.refresh_from_db()
        self.assertIsNone(device.responsible_employee)

    def test_admin_can_access_schema_viewer(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/schema-viewer/").status_code, 200)
        self.assertEqual(self.client.get("/schema-viewer/schema/").status_code, 200)


class AdminUserManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = "Strong-Inventory-Pass-99!"
        cls.admin = User.objects.create_user(
            "admin_user", password=cls.password, is_staff=True, is_superuser=True
        )
        cls.regular = User.objects.create_user("regular_user", password=cls.password)
        cls.emp_free = make_employee(name="Ewa Wolna")
        cls.emp_free_2 = make_employee(name="Tomasz Wolny")
        cls.emp_taken = make_employee(name="Jan Zajęty", account=cls.regular)

    def setUp(self):
        self.client.force_login(self.admin)

    def test_user_management_views_require_login(self):
        self.client.logout()
        urls = [
            reverse("user_list"),
            reverse("user_create"),
            reverse("user_update", args=[self.regular.pk]),
        ]
        for url in urls:
            for method in (self.client.get, self.client.post):
                with self.subTest(url=url, method=method.__name__):
                    self.assertRedirects(method(url), reverse("login") + f"?next={url}")

    def test_user_list_displays_users_roles_and_employees(self):
        response = self.client.get(reverse("user_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "admin_user")
        self.assertContains(response, "regular_user")
        self.assertContains(response, "Administrator")
        self.assertContains(response, "Użytkownik")
        self.assertContains(response, "Jan Zajęty")

    def test_admin_creates_regular_user_linked_to_employee_and_user_can_login(self):
        response = self.client.post(
            reverse("user_create"),
            {
                "username": "ewa_k",
                "password1": self.password,
                "password2": self.password,
                "role": "user",
                "employee": self.emp_free.pk,
            },
            follow=True,
        )
        self.assertRedirects(response, reverse("user_list"))
        self.assertContains(response, "Utworzono konto „ewa_k”.")
        created = User.objects.get(username="ewa_k")
        self.assertFalse(created.is_staff)
        self.assertFalse(created.is_superuser)
        self.emp_free.refresh_from_db()
        self.assertEqual(self.emp_free.account, created)

        # Newly created user can log in
        self.client.logout()
        login_response = self.client.post(
            reverse("login"), {"username": "ewa_k", "password": self.password}
        )
        self.assertRedirects(login_response, reverse("home"))

    def test_admin_creates_admin_user_with_staff_and_superuser_flags(self):
        response = self.client.post(
            reverse("user_create"),
            {
                "username": "second_admin",
                "password1": self.password,
                "password2": self.password,
                "role": "admin",
                "employee": "",
            },
        )
        self.assertRedirects(response, reverse("user_list"))
        created = User.objects.get(username="second_admin")
        self.assertTrue(created.is_staff)
        self.assertTrue(created.is_superuser)

    def test_create_rejects_already_linked_employee(self):
        response = self.client.post(
            reverse("user_create"),
            {
                "username": "someone_else",
                "password1": self.password,
                "password2": self.password,
                "role": "user",
                "employee": self.emp_taken.pk,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("employee", response.context["form"].errors)
        self.assertFalse(User.objects.filter(username="someone_else").exists())

    def test_admin_updates_role_active_status_and_employee_link(self):
        response = self.client.post(
            reverse("user_update", args=[self.regular.pk]),
            {
                "username": "regular_user",
                "is_active": "on",
                "role": "admin",
                "employee": self.emp_free_2.pk,
            },
        )
        self.assertRedirects(response, reverse("user_list"))
        self.regular.refresh_from_db()
        self.emp_taken.refresh_from_db()
        self.emp_free_2.refresh_from_db()
        self.assertTrue(self.regular.is_staff)
        self.assertTrue(self.regular.is_superuser)
        self.assertIsNone(self.emp_taken.account)
        self.assertEqual(self.emp_free_2.account, self.regular)

        # Demote back to regular user, unlink employee, and deactivate
        response = self.client.post(
            reverse("user_update", args=[self.regular.pk]),
            {
                "username": "regular_user",
                "role": "user",
                "employee": "",
            },
        )
        self.assertRedirects(response, reverse("user_list"))
        self.regular.refresh_from_db()
        self.emp_free_2.refresh_from_db()
        self.assertFalse(self.regular.is_staff)
        self.assertFalse(self.regular.is_superuser)
        self.assertFalse(self.regular.is_active)
        self.assertIsNone(self.emp_free_2.account)

    def test_admin_cannot_demote_or_deactivate_self(self):
        response = self.client.post(
            reverse("user_update", args=[self.admin.pk]),
            {
                "username": "admin_user",
                "role": "user",
                "employee": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        errors = response.context["form"].errors
        self.assertIn("role", errors)
        self.assertIn("is_active", errors)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_staff)
        self.assertTrue(self.admin.is_superuser)
        self.assertTrue(self.admin.is_active)

    def test_user_management_writes_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        for name, args in (
            ("user_create", []),
            ("user_update", [self.regular.pk]),
        ):
            with self.subTest(name=name):
                self.assertEqual(
                    client.post(
                        reverse(name, args=args), {"username": "x"}
                    ).status_code,
                    403,
                )
        client.get(reverse("user_create"))
        response = client.post(
            reverse("user_create"),
            {
                "username": "csrf_ok_user",
                "password1": self.password,
                "password2": self.password,
                "role": "user",
                "employee": "",
                "csrfmiddlewaretoken": client.cookies[settings.CSRF_COOKIE_NAME].value,
            },
        )
        self.assertRedirects(response, reverse("user_list"))
        self.assertTrue(User.objects.filter(username="csrf_ok_user").exists())
