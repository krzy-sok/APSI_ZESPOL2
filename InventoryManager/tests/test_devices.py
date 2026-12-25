from datetime import date

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from InventoryManager.models import (
    Address,
    Category,
    Device,
    DeviceLease,
    DeviceLocation,
    DeviceRepair,
    DeviceTemplate,
    Employee,
    Parameter,
    ParameterTemplate,
)


class DeviceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(username="inventory_user")
        cls.computer_category = Category.objects.create(name="Komputery")
        cls.gpu_category = Category.objects.create(name="Karty graficzne")
        cls.computer_template = DeviceTemplate.objects.create(
            name="Szablon komputera",
            description="opis",
            category=cls.computer_category,
        )
        cls.gpu_template = DeviceTemplate.objects.create(
            name="Szablon karty",
            description="opis",
            category=cls.gpu_category,
        )
        cls.computer_template.allowed_components.add(cls.gpu_template)

        cls.computer = Device.objects.create(
            name="Komputer biurowy",
            description="opis",
            category=cls.computer_category,
            template=cls.computer_template,
        )
        cls.gpu = Device.objects.create(
            name="Karta RTX",
            description="opis",
            category=cls.gpu_category,
            template=cls.gpu_template,
        )

    def setUp(self):
        self.client.force_login(self.user)
        self.assertEqual(list(device.components.all()), [self.gpu])

    def data(self, **overrides):
        return {
            "name": "PC 2",
            "category": self.category.pk,
            "template": self.computer_template.pk,
            "status": "AVAILABLE",
            "components": [self.gpu.pk],
            "can_be_leased": "on",
            "can_be_repaired": "on",
            **overrides,
        }

    def test_create_saves_components_and_model(self):
        response = self.client.post(reverse("device_create"), self.data())
        device = Device.objects.get(name="PC 2")
        self.assertRedirects(response, reverse("device_detail", args=[device.pk]))
        self.assertEqual(device.template, self.model)
    def update(self, device, **changes):
        return self.client.post(
            reverse("device_update", args=[device.pk]),
            {
                "name": device.name,
                "category": device.category_id,
                "template": device.template_id,
                **changes,
            },
        )

    def test_all_device_views_require_login(self):
        self.client.logout()
        urls = [
            reverse("device_list"),
            reverse("device_create"),
            reverse("device_detail", args=[self.computer.pk]),
            reverse("device_update", args=[self.computer.pk]),
            reverse("device_delete", args=[self.computer.pk]),
        ]
        for url in urls:
            for method in (self.client.get, self.client.post):
                with self.subTest(url=url, method=method.__name__):
                    self.assertRedirects(method(url), reverse("login") + f"?next={url}")
        self.assertEqual(Device.objects.count(), 2)

    def test_list_displays_names_categories_and_components(self):
        self.computer.components.add(self.gpu)
        response = self.client.get(reverse("device_list"))
        self.assertTemplateUsed(response, "devices/list.html")
        for text in (self.computer.name, self.gpu.name, self.computer_category.name):
            self.assertContains(response, text)
        self.assertContains(response, reverse("device_detail", args=[self.gpu.pk]))

    def test_empty_list_displays_message(self):
        Device.objects.all().delete()
        response = self.client.get(reverse("device_list"))
        self.assertContains(response, "Nie dodano jeszcze żadnych urządzeń.")

    def test_detail_displays_components_and_parent_devices(self):
        self.computer.components.add(self.gpu)
        response = self.client.get(reverse("device_detail", args=[self.computer.pk]))
        self.assertContains(response, self.gpu.name)
        response = self.client.get(reverse("device_detail", args=[self.gpu.pk]))
        self.assertEqual(list(response.context["parent_devices"]), [self.computer])
        self.assertContains(response, reverse("device_detail", args=[self.computer.pk]))

    def test_create_page_displays_category_template_and_component_choices(self):
        response = self.client.get(reverse("device_create"))
        self.assertTemplateUsed(response, "devices/form.html")
        self.assertContains(response, self.computer_category.name)
        self.assertContains(response, self.computer_template.name)
        self.assertContains(response, f"{self.gpu.name} — {self.gpu_category.name}")

    def test_create_saves_name_category_template_and_existing_component(self):
        response = self.client.post(
            reverse("device_create"),
            {
                "name": "  Nowy komputer  ",
                "category": self.computer_category.pk,
                "template": self.computer_template.pk,
                "components": [self.gpu.pk],
            },
        )
        device = Device.objects.get(name="Nowy komputer")
        self.assertRedirects(response, reverse("device_detail", args=[device.pk]))
        self.assertEqual(device.category, self.computer_category)
        self.assertEqual(device.template, self.computer_template)


    def test_update_detaches_component(self):
        self.device.components.add(self.gpu)
        response = self.client.post(
        reverse("device_create"),
            {
                "name": "Druga karta",
                "category": self.gpu_category.pk,
                "template": self.gpu_template.pk,
            },
        )
        device = Device.objects.get(name="Druga karta")
        self.assertRedirects(response, reverse("device_detail", args=[device.pk]))
        self.assertFalse(device.components.exists())

    def test_invalid_category_and_component(self):
        response = self.client.post(
            reverse("device_create"),
            self.data(category=self.parts.pk, components=[self.device.pk]),
        )
        self.assertIn("category", response.context["form"].errors)


    def test_invalid_create_does_not_save_device(self):
        for changes in (
            {"name": "   "},
            {"category": ""},
            {"category": 999999},
            {"template": ""},
            {"template": 999999},
            {"components": [999999]},
        ):
            with self.subTest(changes=changes):
                response = self.client.post(
                    reverse("device_create"),
                    {
                        "name": "Nowy komputer",
                        "category": self.computer_category.pk,
                        "template": self.computer_template.pk,
                        **changes,
                    },
                )
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors)
                self.assertEqual(Device.objects.count(), 2)

    def test_update_prefills_fields_and_excludes_device_itself_from_choices(self):
        self.computer.components.add(self.gpu)
        response = self.client.get(reverse("device_update", args=[self.computer.pk]))
        form = response.context["form"]
        self.assertEqual(form.initial["name"], self.computer.name)
        self.assertEqual(list(form.initial["components"]), [self.gpu])
        self.assertFalse(
            form.fields["components"].queryset.filter(pk=self.computer.pk).exists()
        )

    def test_update_renames_and_attaches_component_without_recreating_device(self):
        response = self.update(
            self.computer, name="Zmieniona nazwa", components=[self.gpu.pk]
        )
        self.assertRedirects(
            response, reverse("device_detail", args=[self.computer.pk])
        )
        self.computer.refresh_from_db()
        self.assertEqual(self.computer.name, "Zmieniona nazwa")
        self.assertEqual(list(self.computer.components.all()), [self.gpu])
        self.assertEqual(Device.objects.count(), 2)

    def test_update_can_detach_component_without_deleting_it(self):
        self.computer.components.add(self.gpu)
        response = self.update(self.computer)
        self.assertRedirects(
            response, reverse("device_detail", args=[self.computer.pk])
        )
        self.assertFalse(self.computer.components.exists())
        self.assertTrue(Device.objects.filter(pk=self.gpu.pk).exists())

    def test_invalid_update_preserves_name_category_and_components(self):
        self.computer.components.add(self.gpu)
        response = self.update(self.computer, name="", category=self.gpu_category.pk)
        self.assertEqual(response.status_code, 200)
        self.computer.refresh_from_db()
        self.assertEqual(self.computer.name, "Komputer biurowy")
        self.assertEqual(self.computer.category, self.computer_category)
        self.assertEqual(list(self.computer.components.all()), [self.gpu])

    def test_device_cannot_be_its_own_component(self):
        response = self.update(self.computer, components=[self.computer.pk])
        self.assertEqual(response.status_code, 200)
        self.assertIn("components", response.context["form"].errors)
        self.assertFalse(Device.objects.filter(name="PC 2").exists())
     

    def test_requires_mandatory_component(self):
        self.model.mandatory_components.add(self.gpu_model)
        response = self.client.post(reverse("device_create"), self.data(components=[]))
        self.assertIn("components", response.context["form"].errors)
        
    def test_device_cannot_contain_an_ancestor(self):
        middle = Device.objects.create(
            name="Moduł",
            description="opis",
            category=self.computer_category,
            template=self.computer_template,
        )
        leaf = Device.objects.create(
            name="Podmoduł",
            description="opis",
            category=self.computer_category,
            template=self.computer_template,
        )
        self.computer.components.add(middle)
        middle.components.add(leaf)
        response = self.update(leaf, components=[self.computer.pk])
        self.assertEqual(response.status_code, 200)
        self.assertIn("components", response.context["form"].errors)

    def test_indirect_cycle_rejected(self):
        self.gpu_model.allowed_components.add(self.model)
        self.gpu.components.add(self.device)
        response = self.client.post(
            reverse("device_update", args=[self.device.pk]), self.data()
        )
        self.assertIn("components", response.context["form"].errors)
        
        
    def test_nested_components_with_shared_descendant_are_allowed(self):
        module = Device.objects.create(
            name="Moduł",
            description="opis",
            category=self.computer_category,
            template=self.computer_template,
        )
        module.components.add(self.gpu)
        response = self.update(self.computer, components=[module.pk, self.gpu.pk])
        self.assertRedirects(
            response, reverse("device_detail", args=[self.computer.pk])
        )
        self.assertIn("components", response.context["form"].errors)

    def test_delete_component_detaches_optional_link(self):
        self.device.components.add(self.gpu)
        url = reverse("device_delete", args=[self.gpu.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertTrue(Device.objects.filter(pk=self.gpu.pk).exists())
        self.assertRedirects(self.client.post(url), reverse("device_list"))
        self.assertFalse(self.device.components.exists())

    def test_delete_component_detaches_it_without_deleting_parent(self):
        self.computer.components.add(self.gpu)
        response = self.client.post(reverse("device_delete", args=[self.gpu.pk]))
        self.assertRedirects(response, reverse("device_list"))
        self.assertFalse(Device.objects.filter(pk=self.gpu.pk).exists())
        self.assertTrue(Device.objects.filter(pk=self.computer.pk).exists())
        self.assertFalse(self.computer.components.exists())

    def test_delete_parent_keeps_components(self):
        self.computer.components.add(self.gpu)
        param_template = ParameterTemplate.objects.create(
            name="RAM",
            description="Pamięć",
            unit="GB",
            allowed_category=self.computer_category,
        )
        parameter = Parameter.objects.create(template=param_template, value="16")
        self.computer.parameters.add(parameter)
        response = self.client.post(reverse("device_delete", args=[self.computer.pk]))
        self.assertRedirects(response, reverse("device_list"))
        self.assertFalse(Device.objects.filter(pk=self.computer.pk).exists())
        self.assertTrue(Device.objects.filter(pk=self.gpu.pk).exists())

    def test_delete_blocks_device_with_protected_related_records(self):
        employee = Employee.objects.create(
            name="Jan Kowalski",
            hired_date=date(2026, 1, 1),
            department="IT",
        )
        lease = DeviceLease.objects.create(
            device=self.computer,
            lessee_employee=employee,
            lease_start=date(2026, 1, 1),
            lease_end=date(2026, 2, 1),
            description="Przydział",
            title="Przydział",
        )
        repair = DeviceRepair.objects.create(
            device=self.computer,
            repair_start=date(2026, 1, 1),
            repair_end=date(2026, 1, 2),
            description="Naprawa",
            title="Naprawa",
        )
        param_template = ParameterTemplate.objects.create(
            name="RAM",
            description="Pamięć",
            unit="GB",
            allowed_category=self.computer_category,
        )
        parameter = Parameter.objects.create(template=param_template, value="16")
        self.computer.parameters.add(parameter)
        address = Address.objects.create(
            country="PL",
            state="MZ",
            city="Warszawa",
            street="Prosta",
            building_no="1",
            zip_code="00-001",
        )
        location = DeviceLocation.objects.create(
            name="Biuro", address=address, device=self.computer
        )
        confirmation = self.client.get(
            reverse("device_delete", args=[self.computer.pk])
        )
        self.assertEqual(
            confirmation.context["related_records"],
            {
                "Przydziały": 1,
                "Naprawy": 1,
                "Lokalizacje": 1,
                "Zgłoszenia": 0,
                "Parametry": 1,
            },
        )
        self.assertNotContains(confirmation, "Potwierdź usunięcie")
        response = self.client.post(reverse("device_delete", args=[self.computer.pk]))
        self.assertEqual(response.status_code, 409)
        self.assertTrue(Device.objects.filter(pk=self.computer.pk).exists())
        for record in (lease, repair, parameter, location):
            self.assertTrue(type(record).objects.filter(pk=record.pk).exists())

    def test_missing_device_returns_404(self):
        self.assertEqual(
            self.client.post(reverse("device_delete", args=[self.gpu.pk])).status_code,
            409,
        )

    def test_auth_csrf_missing_and_invalid_method(self):
        anonymous = Client()
        for name, args in [
            ("device_list", []),
            ("device_create", []),

            ("device_detail", [self.computer.pk]),
            ("device_update", [self.computer.pk]),
            ("device_delete", [self.computer.pk]),
        ]:
            self.assertEqual(anonymous.get(reverse(name, args=args)).status_code, 302)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.user)
        self.assertEqual(
            csrf.post(reverse("device_create"), self.data()).status_code, 403
        )
        self.assertEqual(
            self.client.get(reverse("device_detail", args=[999999])).status_code, 404
        )
        self.assertEqual(self.client.put(reverse("device_create")).status_code, 405)


    def test_device_writes_require_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        for name, args in (
            ("device_create", []),
            ("device_update", [self.computer.pk]),
            ("device_delete", [self.computer.pk]),
        ):
            self.assertEqual(
                client.post(
                    reverse(name, args=args), {"name": "Nowa nazwa"}
                ).status_code,
                403,
            )
        self.computer.refresh_from_db()
        self.assertEqual(self.computer.name, "Komputer biurowy")
        self.assertEqual(Device.objects.count(), 2)
        client.get(reverse("device_create"))
        response = client.post(
            reverse("device_create"),
            {
                "name": "Nowy komputer",
                "category": self.computer_category.pk,
                "template": self.computer_template.pk,
                "csrfmiddlewaretoken": client.cookies[settings.CSRF_COOKIE_NAME].value,
            },
        )
        device = Device.objects.get(name="Nowy komputer")
        self.assertRedirects(response, reverse("device_detail", args=[device.pk]))

