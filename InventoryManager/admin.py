from django.contrib import admin

from .models import (
    Category,
    DeviceTemplate,
    Device,
    DeviceLease,
    DeviceLocation,
    DeviceRepair,
    Employee,
    ParameterTemplate,
    Parameter,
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
