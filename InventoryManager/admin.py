from django.contrib import admin

from .models import (
    Category,
    Device,
    DeviceLease,
    DeviceLocation,
    DeviceRepair,
    DeviceReport,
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


@admin.register(DeviceReport)
class DeviceReportAdmin(admin.ModelAdmin):
    list_display = ("title", "device", "reporter", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("title", "device__name", "reporter__name")
    list_select_related = ("device", "reporter")
