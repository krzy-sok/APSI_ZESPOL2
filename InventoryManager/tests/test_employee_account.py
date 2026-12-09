from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from InventoryManager.models import Address, Employee

from .helpers import make_employee

User = get_user_model()


class EmployeeAccountModelTests(TestCase):
    def test_employee_without_account_saves(self):
        employee = make_employee()
        self.assertIsNone(employee.account)

    def test_account_cannot_belong_to_two_employees(self):
        user = User.objects.create_user("jan", password="x")
        make_employee(account=user)
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_employee(account=user)

    def test_deleting_account_keeps_employee(self):
        user = User.objects.create_user("jan", password="x")
        employee = make_employee(account=user)
        user.delete()
        employee.refresh_from_db()
        self.assertIsNone(employee.account)

    def test_account_without_employee_is_valid(self):
        user = User.objects.create_user("admin2", password="x")
        self.assertFalse(hasattr(user, "employee"))


class EmployeeAccountAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser("admin", password="x")
        cls.user_a = User.objects.create_user("anna", password="x")
        cls.user_b = User.objects.create_user("bartek", password="x")
        # Employee address FKs are null=True but not blank=True, so the admin
        # form requires them.
        cls.address = Address.objects.create(
            country="PL",
            state="Mazowieckie",
            city="Warszawa",
            street="Prosta",
            building_no="1",
            zip_code="00-001",
        )

    def setUp(self):
        self.client.force_login(self.admin)

    def form_data(self, employee, **extra):
        return {
            "name": employee.name,
            "hired_date": "2020-01-01",
            "department": employee.department,
            "work_address": self.address.pk,
            "living_address": self.address.pk,
            "account": "",
            **extra,
        }

    def change_url(self, employee):
        return reverse("admin:InventoryManager_employee_change", args=[employee.pk])

    def test_list_shows_account_column(self):
        make_employee(name="Ewa", account=self.user_a)
        response = self.client.get(
            reverse("admin:InventoryManager_employee_changelist")
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ewa")
        self.assertContains(response, "anna")

    def test_list_search_by_department(self):
        make_employee(name="Ewa", department="Księgowość")
        make_employee(name="Olek", department="IT")
        response = self.client.get(
            reverse("admin:InventoryManager_employee_changelist"), {"q": "Księg"}
        )
        self.assertContains(response, "Ewa")
        self.assertNotContains(response, "Olek")

    def test_form_has_account_field(self):
        employee = make_employee()
        response = self.client.get(self.change_url(employee))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="account"')

    def test_account_autocomplete_searches_users(self):
        response = self.client.get(
            reverse("admin:autocomplete"),
            {
                "term": "ann",
                "app_label": "InventoryManager",
                "model_name": "employee",
                "field_name": "account",
            },
        )
        self.assertEqual(response.status_code, 200)
        names = [r["text"] for r in response.json()["results"]]
        self.assertEqual(names, ["anna"])

    def test_admin_links_account(self):
        employee = make_employee()
        response = self.client.post(
            self.change_url(employee), self.form_data(employee, account=self.user_a.pk)
        )
        self.assertEqual(response.status_code, 302)
        employee.refresh_from_db()
        self.assertEqual(employee.account, self.user_a)

    def test_taken_account_shows_error_and_changes_nothing(self):
        make_employee(account=self.user_a)
        other = make_employee()
        response = self.client.post(
            self.change_url(other), self.form_data(other, account=self.user_a.pk)
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "errornote")
        other.refresh_from_db()
        self.assertIsNone(other.account)
        self.assertEqual(Employee.objects.filter(account=self.user_a).count(), 1)

    def test_empty_account_unlinks(self):
        employee = make_employee(account=self.user_a)
        response = self.client.post(self.change_url(employee), self.form_data(employee))
        self.assertEqual(response.status_code, 302)
        employee.refresh_from_db()
        self.assertIsNone(employee.account)
