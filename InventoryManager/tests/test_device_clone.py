from django.test import TestCase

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
