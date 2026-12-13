from django.conf import settings
from django.db import models
from django.db.models import Exists, OuterRef, Q
from django.db.models.constraints import CheckConstraint
from django.utils import timezone

from InventoryManager.access import employee_for, is_admin


class DeviceStatus(models.TextChoices):
    AVAILABLE = "AVAILABLE"
    RESERVED = "RESERVED"
    LEASED = "LEASED"
    IN_REPAIR = "IN_REPAIR"
    BROKEN = "BROKEN"
    NOT_IN_COMPANY = "NOT_IN_COMPANY"


class DeviceQuerySet(models.QuerySet):
    def leased_to(self, employee, on=None):
        """Devices with a lease to `employee` that covers the day `on`.

        `on` defaults to today (local date). All conditions apply to the same
        lease, and each device appears once. Company leases never match.
        """
        if employee is None:
            return self.none()
        on = on or timezone.localdate()
        return self.filter(
            devicelease__lessee_employee=employee,
            devicelease__lease_start__lte=on,
            devicelease__lease_end__gte=on,
        ).distinct()

    def assigned_to(self, employee, on=None):
        """Devices currently leased to `employee` or where `employee` is responsible.

        `on` defaults to today (local date). Each device appears at most once.
        """
        if employee is None:
            return self.none()
        on = on or timezone.localdate()
        active_lease = DeviceLease.objects.filter(
            device_id=OuterRef("pk"),
            lessee_employee=employee,
            lease_start__lte=on,
            lease_end__gte=on,
        )
        return self.filter(Q(responsible_employee=employee) | Exists(active_lease))

    def visible_to(self, user, on=None):
        """Devices `user` is allowed to view.

        Admins see all devices; regular users see only devices their linked
        Employee currently leases or is responsible for; anonymous or unlinked
        regular users see none.
        """
        if user is None or not user.is_authenticated:
            return self.none()
        if is_admin(user):
            return self
        return self.assigned_to(employee_for(user), on=on)


class Category(models.Model):
    name = models.CharField()
    description = models.CharField()

    def __str__(self):
        return self.name


# html input types
class ParameterType(models.TextChoices):
    TEXT = "text"
    NUMBER = "number"


class ParameterTemplate(models.Model):
    name = models.CharField()
    description = models.CharField()
    unit = models.CharField()
    #  control
    parameter_type = models.CharField(
        choices=ParameterType.choices, default=ParameterType.NUMBER
    )
    # todo: value validator?

    allowed_category = models.ForeignKey(Category, on_delete=models.PROTECT)

    # archiving unused templates - temporary unavailability
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Parameter(models.Model):
    template = models.ForeignKey(ParameterTemplate, on_delete=models.PROTECT)
    # todo: value as float? as separate entity?
    #  software can be a "device" in this task - software semantic versioning is best suited as str
    value = models.CharField()

    def __str__(self):
        return f"{self.template}: {self.value}"


class DeviceTemplate(models.Model):
    name = models.CharField()
    description = models.CharField()
    # todo make from other template - tree struct
    #       if so add sealed prop - should ti prohibit making a child
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    mandatory_components = models.ManyToManyField(
        "self",
        symmetrical=False,
        blank=True,
        related_name="template_mandatory_components",
    )
    allowed_components = models.ManyToManyField(
        "self",
        symmetrical=False,
        blank=True,
        related_name="template_allowed_components",
    )
    mandatory_parameters = models.ManyToManyField(
        ParameterTemplate,
        symmetrical=False,
        blank=True,
        related_name="template_mandatory_parameters",
    )
    allowed_parameters = models.ManyToManyField(
        ParameterTemplate,
        symmetrical=False,
        blank=True,
        related_name="template_allowed_parameters",
    )

    # archiving unused templates - temporary unavailability
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


# on creation select template
# parameters should be auto filled by new entries created from Templates in mandatory_parameters
# components should not be auto filled - instead force user to select existing component or create new explicitly
#       we dont want an accidental loop or log chain of dependencies to happen
#
class Device(models.Model):
    name = models.CharField()
    description = models.CharField()
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    # for keeping track of mandatory components/ parameters
    # good:
    #   - allows checking for PROTECTed elements during editing
    #   - normalization
    # bad?:
    #   - susceptible to template changes
    template = models.ForeignKey(DeviceTemplate, on_delete=models.PROTECT)

    components = models.ManyToManyField("self", symmetrical=False, blank=True)
    parameters = models.ManyToManyField(Parameter, symmetrical=False, blank=True)
    responsible_employee = models.ForeignKey(
        "Employee",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="responsible_devices",
        verbose_name="Osoba odpowiedzialna",
    )

    objects = DeviceQuerySet.as_manager()

    can_be_leased = models.BooleanField(default=True)
    can_be_repaired = models.BooleanField(default=True)
    status = models.CharField(
        max_length=20,
        choices=DeviceStatus.choices,
        default=DeviceStatus.AVAILABLE,
    )

    def __str__(self):
        return self.name

    def clone(self, name):
        """Create and return a new device calle 'name', based on this one.

        Parameters are copied as new rows.
        The copy starts as AVAILABLE.
        No components and no responsible employee are set.
        """
        copy = Device.objects.create(
            name=name,
            description=self.description,
            category=self.category,
            template=self.template,
            can_be_leased=self.can_be_leased,
            can_be_repaired=self.can_be_repaired,
        )

        old_parameters = list(self.parameters.all())
        new_parameters = Parameter.objects.bulk_create(
            Parameter(
                template_id=p.template_id,
                value=p.value,
            )
            for p in old_parameters
        )
        copy.parameters.set(new_parameters)
        return copy


class Address(models.Model):
    country = models.CharField()
    state = models.CharField()
    city = models.CharField()
    street = models.CharField()
    building_no = models.CharField()
    apartment = models.CharField(blank=True)

    zip_code = models.CharField()


# assumed integration with external system - eg available warehouses
class DeviceLocation(models.Model):
    name = models.CharField()
    address = models.ForeignKey(Address, on_delete=models.PROTECT)
    device = models.ForeignKey(Device, on_delete=models.PROTECT)


# mock - assumed integration with hr system
class Employee(models.Model):
    name = models.CharField()
    hired_date = models.DateField()
    department = models.CharField()

    # optional login account; set by an admin
    account = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employee",
    )

    work_address = models.ForeignKey(
        Address, on_delete=models.SET_NULL, null=True, related_name="emp_work_address"
    )
    living_address = models.ForeignKey(
        Address, on_delete=models.SET_NULL, null=True, related_name="emp_living_address"
    )

    def __str__(self):
        return self.name


# mock - assumed integration with associated partners system
class Company(models.Model):
    name = models.CharField()

    address = models.ForeignKey(Address, on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return self.name


class DeviceLease(models.Model):
    device = models.ForeignKey(Device, on_delete=models.PROTECT)

    # exactly one of the two lessees must be set (see constraint below)
    lessee_employee = models.ForeignKey(
        Employee, on_delete=models.PROTECT, null=True, blank=True
    )
    lessee_company = models.ForeignKey(
        Company, on_delete=models.PROTECT, null=True, blank=True
    )

    lease_start = models.DateField()
    lease_end = models.DateField()
    description = models.CharField()
    title = models.CharField()

    class Meta:
        constraints = [
            # Enforce that EXACTLY ONE lessee is set
            CheckConstraint(
                condition=(
                    Q(lessee_employee__isnull=False, lessee_company__isnull=True)
                    | Q(lessee_employee__isnull=True, lessee_company__isnull=False)
                ),
                name="device_lease_exactly_one_lessee",
                violation_error_message=(
                    "Przydział musi mieć dokładnie jednego odbiorcę: "
                    "Pracownika albo firmę."
                ),
            ),
        ]


class DeviceRepair(models.Model):
    device = models.ForeignKey(Device, on_delete=models.PROTECT)
    repair_start = models.DateField()
    repair_end = models.DateField()
    description = models.CharField()
    title = models.CharField()


class DeviceReportStatus(models.TextChoices):
    OPEN = "OPEN", "Otwarte"
    CLOSED = "CLOSED", "Zamknięte"


class DeviceReport(models.Model):
    """Zgłoszenie: an Employee reports a problem with a leased Device.

    Does not change Device.status and does not create a DeviceRepair.
    """

    device = models.ForeignKey(Device, on_delete=models.PROTECT)
    reporter = models.ForeignKey(Employee, on_delete=models.PROTECT)
    title = models.CharField("Tytuł", max_length=200)
    description = models.TextField("Opis problemu")
    status = models.CharField(
        max_length=10,
        choices=DeviceReportStatus.choices,
        default=DeviceReportStatus.OPEN,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title
