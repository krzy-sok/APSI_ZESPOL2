from django.db import models


class DeviceStatus(models.TextChoices):
    AVAILABLE = "AVAILABLE"
    RESERVED ="RESERVED"
    LEASED = "LEASED"
    IN_REPAIR = "IN_REPAIR"
    BROKEN = "BROKEN"
    NOT_IN_COMPANY = "NOT_IN_COMPANY"


class Category(models.Model):
    name = models.CharField()
    allowed_sub_components = models.ManyToManyField(
        "self", symmetrical=False, blank=True
    )

    def __str__(self):
        return self.name


class ParameterTemplate(models.Model):
    name = models.CharField()
    unit = models.CharField()
  
    allowed_category = models.ForeignKey(Category, on_delete=models.PROTECT)

    # archiving unused templates - temporary unavailability
    is_active = models.BooleanField(default=True)
    def __str__(self):
        return self.name

class Parameter(models.Model):
    template = models.ForeignKey(ParameterTemplate, on_delete=models.PROTECT)
    value = models.CharField()

    def __str__(self):
        return self.name


class DeviceTemplate(models.Model):
    name = models.CharField()
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    mandatory_components = models.ManyToManyField("self", symmetrical=False, blank=True)
    allowed_components = models.ManyToManyField("self", symmetrical=False, blank=True)
    mandatory_parameters = models.ManyToManyField(ParameterTemplate, symmetrical=False, blank=True)
    allowed_parameters = models.ManyToManyField(ParameterTemplate, symmetrical=False, blank=True)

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

    can_be_leased = models.BooleanField(default=True)
    can_be_repaired = models.BooleanField(default=True)
    status = models.TextChoices(DeviceStatus)
    def __str__(self):
        return self.name


class Employee(models.Model):
    name = models.CharField()
    hired_date = models.DateField()
    # placeholders
    department = models.CharField()

    def __str__(self):
        return self.name

# cascade but device/owner records should not be deleted - just marked unavailable
#  in case one of they is deleted anyway lease history is not that critical
class DeviceLease(models.Model):
    device = models.ForeignKey(Device, on_delete=models.CASCADE)
    owner = models.ForeignKey(Employee, on_delete=models.CASCADE)
    lease_start = models.DateField()
    lease_end = models.DateField()
    description = models.CharField()
    title = models.CharField()


# cascade but device/owner records should not be deleted - just marked unavailable
#  in case one of they is deleted anyway repair history is not that critical
class DeviceRepair(models.Model):
    device = models.ForeignKey(Device, on_delete=models.CASCADE)
    repair_start = models.DateField()
    repair_end = models.DateField()
    description = models.CharField()
    title = models.CharField()


# TODO: list of countries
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
    address = models.ForeignKey(Address, on_delete=models.RESTRICT)
    device = models.ForeignKey(Device, on_delete=models.CASCADE)

