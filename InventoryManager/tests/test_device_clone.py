from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from InventoryManager.models import (
    Device,
    DeviceStatus,
    Parameter,
    ParameterTemplate,
)
from InventoryManager.tests.helpers import make_device, make_employee, make_lease


class DeviceCloneModelTests(TestCase):
    def setUp(self):
        self.original = make_device(
            name="Laptop",
            description="Laptop biurowy",
            can_be_leased=False,
            can_be_repaired=False,
            status=DeviceStatus.BROKEN,
            responsible_employee=make_employee(),
        )
        ram = ParameterTemplate.objects.create(
            name="RAM",
            description="Pamięć",
            unit="GB",
            allowed_category=self.original.category,
        )
        self.parameter = Parameter.objects.create(template=ram, value="16")
        self.original.parameters.add(self.parameter)

    def test_clone_is_a_new_device_with_copied_fields(self):
        copy = self.original.clone("Laptop (kopia)")
        copy.refresh_from_db()

        self.assertNotEqual(copy.pk, self.original.pk)
        self.assertEqual(copy.name, "Laptop (kopia)")
        for field in (
            "description",
            "category",
            "template",
            "can_be_leased",
            "can_be_repaired",
        ):
            with self.subTest(field=field):
                self.assertEqual(getattr(copy, field), getattr(self.original, field))

    def test_clone_starts_available_without_responsible_employee(self):
        copy = self.original.clone("Kopia")

        self.assertEqual(copy.status, DeviceStatus.AVAILABLE)
        self.assertIsNone(copy.responsible_employee)

    def test_clone_gets_its_own_parameter_rows(self):
        copy = self.original.clone("Kopia")

        copied = copy.parameters.get()
        self.assertNotEqual(copied.pk, self.parameter.pk)
        self.assertEqual(copied.template, self.parameter.template)
        self.assertEqual(copied.value, "16")

        copied.value = "32"
        copied.save()
        self.parameter.refresh_from_db()
        self.assertEqual(self.parameter.value, "16")

    def test_clone_works_without_parameters(self):
        self.original.parameters.clear()

        copy = self.original.clone("Kopia")

        self.assertFalse(copy.parameters.exists())

    def test_clone_has_no_components_parents_or_leases(self):
        component = make_device()
        parent = make_device()
        self.original.components.add(component)
        parent.components.add(self.original)
        make_lease(device=self.original)

        copy = self.original.clone("Kopia")

        self.assertFalse(copy.components.exists())
        self.assertFalse(Device.objects.filter(components=copy).exists())
        self.assertFalse(copy.devicelease_set.exists())

    def test_clone_does_not_change_the_original(self):
        component = make_device()
        self.original.components.add(component)

        self.original.clone("Kopia")

        self.original.refresh_from_db()
        self.assertEqual(self.original.name, "Laptop")
        self.assertEqual(self.original.status, DeviceStatus.BROKEN)
        self.assertIsNotNone(self.original.responsible_employee)
        self.assertEqual(list(self.original.components.all()), [component])
        self.assertEqual(list(self.original.parameters.all()), [self.parameter])


class DeviceCloneViewTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user(
            username="inventory_admin", is_staff=True
        )
        self.client.force_login(self.admin)
        self.device = make_device(name="Laptop")
        self.url = reverse("device_clone", args=[self.device.pk])

    def add_parameter(self):
        serial = ParameterTemplate.objects.create(
            name="Numer seryjny",
            description="Numer seryjny",
            unit="",
            allowed_category=self.device.category,
        )
        self.device.parameters.add(
            Parameter.objects.create(template=serial, value="SN-001")
        )

    def test_page_suggests_a_name_and_creates_nothing(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "devices/clone_form.html")
        self.assertContains(response, 'value="Laptop (kopia)"')
        self.assertEqual(Device.objects.count(), 1)

    def test_warning_is_shown_only_when_there_are_parameters(self):
        self.assertNotContains(self.client.get(self.url), "numer seryjny")
        self.add_parameter()
        self.assertContains(self.client.get(self.url), "numer seryjny")

    def test_post_creates_copy_and_redirects_to_it(self):
        self.add_parameter()
        response = self.client.post(self.url, {"name": "  Laptop 2  "}, follow=True)

        copy = Device.objects.get(name="Laptop 2")
        self.assertRedirects(response, reverse("device_detail", args=[copy.pk]))
        self.assertContains(response, "Nowe urządzenie: „Laptop 2”.")
        self.assertEqual(copy.template, self.device.template)
        self.assertEqual(copy.parameters.get().value, "SN-001")
        self.assertEqual(Device.objects.count(), 2)

    def test_empty_name_shows_error_and_creates_nothing(self):
        for name in ("", "   "):
            with self.subTest(name=name):
                response = self.client.post(self.url, {"name": name})
                self.assertEqual(response.status_code, 200)
                self.assertIn("name", response.context["form"].errors)
                self.assertEqual(Device.objects.count(), 1)

    def test_anonymous_user_is_sent_to_login(self):
        self.client.logout()
        for method in (self.client.get, self.client.post):
            with self.subTest(method=method.__name__):
                self.assertRedirects(
                    method(self.url), reverse("login") + f"?next={self.url}"
                )
        self.assertEqual(Device.objects.count(), 1)

    def test_regular_user_gets_403_even_for_own_device(self):
        user = get_user_model().objects.create_user(username="jan")
        self.device.responsible_employee = make_employee(account=user)
        self.device.save()
        self.client.force_login(user)

        self.assertEqual(self.client.get(self.url).status_code, 403)
        response = self.client.post(self.url, {"name": "Kopia"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Device.objects.count(), 1)

    def test_missing_device_returns_404(self):
        url = reverse("device_clone", args=[999999])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {"name": "Kopia"}).status_code, 404)

    def test_post_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)

        response = client.post(self.url, {"name": "Kopia"})

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Device.objects.count(), 1)

    def test_links_are_shown_only_to_admins(self):
        user = get_user_model().objects.create_user(username="jan")
        self.device.responsible_employee = make_employee(account=user)
        self.device.save()
        pages = [
            reverse("device_list"),
            reverse("device_detail", args=[self.device.pk]),
        ]
        link = f'href="{self.url}"'

        for page in pages:
            with self.subTest(page=page, role="admin"):
                self.assertContains(self.client.get(page), link)
        self.client.force_login(user)
        for page in pages:
            with self.subTest(page=page, role="user"):
                self.assertNotContains(self.client.get(page), link)
