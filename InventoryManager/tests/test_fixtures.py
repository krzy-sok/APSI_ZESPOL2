from django.core.management import call_command
from django.test import TestCase

from InventoryManager.models import Employee


class EmployeesFixtureTests(TestCase):
    def test_employees_fixture_loads_five_employees_with_addresses(self):
        call_command("loaddata", "employees", verbosity=0)
        employees = Employee.objects.all()
        self.assertEqual(employees.count(), 5)
        for employee in employees:
            self.assertIsNotNone(employee.work_address, employee.name)
            self.assertIsNotNone(employee.living_address, employee.name)
            self.assertIsNone(employee.account, employee.name)
