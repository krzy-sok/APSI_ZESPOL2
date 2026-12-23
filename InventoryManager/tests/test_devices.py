from datetime import date

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from InventoryManager.models import Category, Device, DeviceRepair, DeviceTemplate


class DeviceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(username="tester")
        cls.category = Category.objects.create(name="Komputery")
        cls.parts = Category.objects.create(name="GPU")
        cls.model = DeviceTemplate.objects.create(name="PC", category=cls.category)
        cls.gpu_model = DeviceTemplate.objects.create(name="Karta", category=cls.parts)
        cls.model.allowed_components.add(cls.gpu_model)
        cls.device = Device.objects.create(
            name="PC 1", category=cls.category, template=cls.model
        )
        cls.gpu = Device.objects.create(
            name="GPU 1", category=cls.parts, template=cls.gpu_model
        )

    def setUp(self):
        self.client.force_login(self.user)

    def data(self, **overrides):
        return {
            "name": "PC 2",
            "category": self.category.pk,
            "template": self.model.pk,
            "status": "AVAILABLE",
            "components": [self.gpu.pk],
            "can_be_leased": "on",
            "can_be_repaired": "on",
            **overrides,
        }

    def test_render_list_and_details(self):
        self.device.components.add(self.gpu)
        self.assertContains(self.client.get(reverse("device_list")), self.device.name)
        self.assertContains(
            self.client.get(reverse("device_detail", args=[self.device.pk])),
            self.gpu.name,
        )
        self.assertContains(
            self.client.get(reverse("device_detail", args=[self.gpu.pk])),
            self.device.name,
        )

    def test_create_saves_components_and_model(self):
        response = self.client.post(reverse("device_create"), self.data())
        device = Device.objects.get(name="PC 2")
        self.assertRedirects(response, reverse("device_detail", args=[device.pk]))
        self.assertEqual(device.template, self.model)
        self.assertEqual(list(device.components.all()), [self.gpu])

    def test_update_detaches_component(self):
        self.device.components.add(self.gpu)
        response = self.client.post(
            reverse("device_update", args=[self.device.pk]), self.data(components=[])
        )
        self.assertRedirects(response, reverse("device_detail", args=[self.device.pk]))
        self.assertFalse(self.device.components.exists())
        self.assertTrue(Device.objects.filter(pk=self.gpu.pk).exists())

    def test_invalid_category_and_component(self):
        response = self.client.post(
            reverse("device_create"),
            self.data(category=self.parts.pk, components=[self.device.pk]),
        )
        self.assertIn("category", response.context["form"].errors)
        self.assertIn("components", response.context["form"].errors)
        self.assertFalse(Device.objects.filter(name="PC 2").exists())

    def test_requires_mandatory_component(self):
        self.model.mandatory_components.add(self.gpu_model)
        response = self.client.post(reverse("device_create"), self.data(components=[]))
        self.assertIn("components", response.context["form"].errors)

    def test_indirect_cycle_rejected(self):
        self.gpu_model.allowed_components.add(self.model)
        self.gpu.components.add(self.device)
        response = self.client.post(
            reverse("device_update", args=[self.device.pk]), self.data()
        )
        self.assertIn("components", response.context["form"].errors)

    def test_delete_component_detaches_optional_link(self):
        self.device.components.add(self.gpu)
        url = reverse("device_delete", args=[self.gpu.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertTrue(Device.objects.filter(pk=self.gpu.pk).exists())
        self.assertRedirects(self.client.post(url), reverse("device_list"))
        self.assertFalse(self.device.components.exists())

    def test_delete_protected_records_and_required_component(self):
        DeviceRepair.objects.create(
            device=self.device,
            title="Naprawa",
            repair_start=date.today(),
            repair_end=date.today(),
        )
        self.assertEqual(
            self.client.post(
                reverse("device_delete", args=[self.device.pk])
            ).status_code,
            409,
        )
        self.model.mandatory_components.add(self.gpu_model)
        self.device.components.add(self.gpu)
        self.assertEqual(
            self.client.post(reverse("device_delete", args=[self.gpu.pk])).status_code,
            409,
        )

    def test_auth_csrf_missing_and_invalid_method(self):
        anonymous = Client()
        for name, args in [
            ("device_list", []),
            ("device_create", []),
            ("device_detail", [self.device.pk]),
            ("device_update", [self.device.pk]),
            ("device_delete", [self.device.pk]),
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
