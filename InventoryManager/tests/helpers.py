"""Shared test helpers: build devices, employees and leases with minimal ceremony."""

import datetime
from itertools import count

from django.utils import timezone

from InventoryManager.models import (
    Category,
    Company,
    Device,
    DeviceLease,
    DeviceTemplate,
    Employee,
)

_seq = count(1)


def make_category(name=None):
    n = next(_seq)
    return Category.objects.create(name=name or f"Kategoria {n}", description="opis")


def make_employee(name=None, **kwargs):
    n = next(_seq)
    kwargs.setdefault("hired_date", datetime.date(2020, 1, 1))
    kwargs.setdefault("department", "IT")
    return Employee.objects.create(name=name or f"Pracownik {n}", **kwargs)


def make_company(name=None):
    n = next(_seq)
    return Company.objects.create(name=name or f"Firma {n}")


def make_device(name=None, category=None, **kwargs):
    """Create a Device with the category and DeviceTemplate it requires."""
    n = next(_seq)
    category = category or make_category()
    template = kwargs.pop("template", None) or DeviceTemplate.objects.create(
        name=f"Szablon {n}", description="opis", category=category
    )
    kwargs.setdefault("description", "opis")
    return Device.objects.create(
        name=name or f"Urządzenie {n}",
        category=category,
        template=template,
        **kwargs,
    )


def make_lease(
    device=None,
    employee=None,
    company=None,
    start=None,
    end=None,
    title=None,
    **kwargs,
):
    """Create a DeviceLease covering today by default.

    With neither `employee` nor `company` given the lease goes to a new Employee.
    Pass `employee=None, company=<Company>` style explicitly to lease to a company.
    """
    n = next(_seq)
    if employee is None and company is None:
        employee = make_employee()
    today = timezone.localdate()
    return DeviceLease.objects.create(
        device=device or make_device(),
        lessee_employee=employee,
        lessee_company=company,
        lease_start=start or today - datetime.timedelta(days=1),
        lease_end=end or today + datetime.timedelta(days=1),
        title=title or f"Przydział {n}",
        description=kwargs.pop("description", "opis"),
        **kwargs,
    )
