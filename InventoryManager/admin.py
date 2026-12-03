from django.contrib import admin

from .models import (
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

# Register your models here.
admin.site.register(Category)
admin.site.register(Employee)
admin.site.register(Device)
admin.site.register(DeviceTemplate)

admin.site.register(DeviceLease)
admin.site.register(DeviceRepair)
admin.site.register(ParameterTemplate)
admin.site.register(Parameter)

admin.site.register(DeviceLocation)
