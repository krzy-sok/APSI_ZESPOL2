import datetime

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from InventoryManager.models import DeviceLease

from .helpers import make_company, make_device, make_employee, make_lease


def lease_kwargs(**extra):
    return {
        "device": make_device(),
        "lease_start": datetime.date(2026, 1, 1),
        "lease_end": datetime.date(2026, 12, 31),
        "title": "T",
        "description": "D",
        **extra,
    }


class LeaseRecipientConstraintTests(TestCase):
    def test_lease_for_employee_only_saves(self):
        lease = make_lease(employee=make_employee())
        self.assertIsNone(lease.lessee_company)
        self.assertEqual(DeviceLease.objects.count(), 1)

    def test_lease_for_company_only_saves(self):
        lease = make_lease(company=make_company())
        self.assertIsNone(lease.lessee_employee)
        self.assertEqual(DeviceLease.objects.count(), 1)

    def test_lease_without_recipient_rejected_by_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            DeviceLease.objects.create(**lease_kwargs())

    def test_lease_with_two_recipients_rejected_by_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            DeviceLease.objects.create(
                **lease_kwargs(
                    lessee_employee=make_employee(), lessee_company=make_company()
                )
            )

    def test_model_validation_reports_missing_recipient(self):
        lease = DeviceLease(**lease_kwargs())
        with self.assertRaises(ValidationError) as ctx:
            lease.full_clean()
        self.assertIn("dokładnie jednego odbiorcę", str(ctx.exception))


class LeaseAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser("admin", password="x")

    def setUp(self):
        self.client.force_login(self.admin)

    def post_data(self, **extra):
        return {
            "device": make_device().pk,
            "lease_start": "2026-01-01",
            "lease_end": "2026-12-31",
            "title": "T",
            "description": "D",
            "lessee_employee": "",
            "lessee_company": "",
            **extra,
        }

    def test_admin_saves_lease_for_employee(self):
        employee = make_employee()
        response = self.client.post(
            reverse("admin:InventoryManager_devicelease_add"),
            self.post_data(lessee_employee=employee.pk),
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(DeviceLease.objects.get().lessee_employee, employee)

    def test_admin_shows_error_for_lease_without_recipient(self):
        response = self.client.post(
            reverse("admin:InventoryManager_devicelease_add"), self.post_data()
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "dokładnie jednego odbiorcę")
        self.assertEqual(DeviceLease.objects.count(), 0)
