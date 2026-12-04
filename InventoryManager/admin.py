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
admin.site.register(Device)
admin.site.register(DeviceTemplate)

admin.site.register(DeviceLease)
admin.site.register(DeviceRepair)
admin.site.register(ParameterTemplate)
admin.site.register(Parameter)

admin.site.register(DeviceLocation)


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("name", "department", "account")
    search_fields = ("name", "department")
    autocomplete_fields = ("account",)
    list_select_related = ("account",)
