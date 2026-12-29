from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from ...models import *
import datetime

class Command(BaseCommand):
    help = "Populates the database with initial data"

    def handle(self, *args, **options):
        reference_date = datetime.datetime(2026, 12, 27)

        User.objects.create_superuser(
            username = "admin",
            password= "1qazXSW@",
            email = "admin@example.com"
        )
        # return super().handle(*args, **options)
        address1, _ = Address.objects.get_or_create(
            country = 'Poland',
            state = "Mazowieckie",
            city = "Warsaw",
            street = "Nowowiejska",
            building_no = "15/19",
            zip_code = "00-665"
        )
        address2, _ = Address.objects.get_or_create(
            country = 'Poland',
            state = "Mazowieckie",
            city = "Warsaw",
            street = "Koszykowa",
            building_no = "75",
            zip_code = "00-662"
        )
        zalej, _ = Employee.objects.get_or_create(
            name = "Andrzej Zalewski",
            hired_date = datetime.datetime(2010, 2, 1),
            department = "Wydział Elektroniki i Technik Informacyjnych",
            work_address = address1
        )
        Employee.objects.get_or_create(
            name = "Mariusz Zając",
            hired_date = datetime.datetime(2010, 2, 1),
            department = "Wydział Matematyki i Nauk Informacyjnych ",
            work_address = address2
        )
        sobczyk, _ = Employee.objects.get_or_create(
            name = "Jerzy Sobczyk",
            hired_date = datetime.datetime(2010, 2, 1),
            department = "Instytut Informatyki",
            work_address = address1
        )

        category_computer, _ = Category.objects.get_or_create(
            name = "Computers",
            description = "Personal computers, stationary and laptops"
        )
        category_computer_component, _ = Category.objects.get_or_create(
            name = "Computers Hardware",
            description = "Computer hardware components"
        )
        category_cable, _ = Category.objects.get_or_create(
            name = "Cables",
            description = "Data transmission cables"
        )
        category_software, _ = Category.objects.get_or_create(
            name = "Software",
            description = "Computer software issued by organization"
        )
        category_peripherals, _ = Category.objects.get_or_create(
            name = "Peripherals",
            description = "Peripheral devices"
        )

        length_param, _ = ParameterTemplate.objects.get_or_create(
            name = "Length",
            unit = "Meter",
            parameter_type = ParameterType.NUMBER,
            allowed_category = category_cable,
            is_active = True
        )
        disk_size_param, _ = ParameterTemplate.objects.get_or_create(
            name = "SSD Size",
            unit = "GB",
            parameter_type = ParameterType.NUMBER,
            allowed_category = category_computer_component,
            is_active = True
        )
        ram_size_param, _ = ParameterTemplate.objects.get_or_create(
            name = "Ram Size",
            unit = "GB",
            parameter_type = ParameterType.NUMBER,
            allowed_category = category_computer_component,
            is_active = True
        )
        software_version_param, _ = ParameterTemplate.objects.get_or_create(
            name = "Version",
            unit = "",
            parameter_type = ParameterType.TEXT,
            allowed_category = category_software,
            is_active = True
        )

        expected_work_time_param, _ = ParameterTemplate.objects.get_or_create(
            name = "Expected work hours",
            unit = "",
            parameter_type = ParameterType.NUMBER,
            allowed_category = category_computer_component,
            is_active = True
        )

        teams_template, _ = DeviceTemplate.objects.get_or_create(
            name = "Microsoft Teams",
            description = "",
            category = category_software,
            is_active = True
        )
        teams_template.mandatory_parameters.set([software_version_param])

        SSD_template,_ = DeviceTemplate.objects.get_or_create(
            name = "SSD",
            description = "",
            category = category_computer_component, 
        )
        SSD_template.mandatory_parameters.set([disk_size_param])

        RAM_template,_ = DeviceTemplate.objects.get_or_create(
            name = "RAM",
            description = "",
            category = category_computer_component,
        )
        RAM_template.mandatory_parameters.set([ram_size_param])

        laptop_template ,_ = DeviceTemplate.objects.get_or_create(
            name = "DELL Latitude",
            description = "",
            category = category_computer,
        )
        laptop_template.mandatory_components.set([SSD_template, RAM_template])
        laptop_template.allowed_components.set([teams_template])

        hdmi_template,_ = DeviceTemplate.objects.get_or_create(
            name = "Hdmi cable",
            description = "",
            category = category_cable, 
        )
        hdmi_template.mandatory_parameters.set([length_param])

        projector_template,_ = DeviceTemplate.objects.get_or_create(
            name = "Philips NeoPix",
            description = "",
            category = category_peripherals, 
        )
        projector_template.mandatory_parameters.set([expected_work_time_param])
        projector_template.allowed_components.set([hdmi_template])

        size265, _ = Parameter.objects.get_or_create(
            template = disk_size_param,
            value = '256'
        )
        size512, _ = Parameter.objects.get_or_create(
            template = disk_size_param,
            value = '512'
        )
        size16, _ = Parameter.objects.get_or_create(
            template = ram_size_param,
            value = '16'
        )

        ssd256, _ = Device.objects.get_or_create(
            name = "Lexar 256GB",
            description = "",
            category = category_computer_component,
            template = laptop_template,
            status = DeviceStatus.LEASED
        )
        ssd256.parameters.set([size265])

        ssd512, _ = Device.objects.get_or_create(
            name = "ADATA 512GB",
            description = "",
            category = category_computer_component,
            template = laptop_template,
            status = DeviceStatus.LEASED
        )
        ssd512.parameters.set([size512])

        ram16, _ = Device.objects.get_or_create(
            name = "Kingston FURY",
            description = "",
            category = category_computer_component,
            template = laptop_template,
            status = DeviceStatus.LEASED
        )
        ram16.parameters.set([size16])

        laptop_256, _ = Device.objects.get_or_create(
            name = "DELL Latitude 5440",
            description = "256 GB",
            category = category_computer,
            template = laptop_template,
            status = DeviceStatus.LEASED
        )
        laptop_256.components.set([ssd256, ram16])

        laptop_512, _ = Device.objects.get_or_create(
            name = "DELL Latitude 5440",
            description = "512 GB",
            category = category_computer,
            template = laptop_template,
            status = DeviceStatus.AVAILABLE
        )
        laptop_512.components.set([ssd512, ram16])


        projector, _ = Device.objects.get_or_create(
            name = "DELL Latitude 5440",
            description = "",
            category = category_peripherals,
            template = projector_template,
            status = DeviceStatus.IN_REPAIR
        )

        _, _ = DeviceLease.objects.get_or_create(
            device = laptop_256,
            lessee_employee = zalej,
            lease_start = reference_date + datetime.timedelta(-100),
            lease_end = reference_date + datetime.timedelta(256),
            title = "Wypożyczenie komputera służbowego",
            description = ""
        )

        _,_ = DeviceReport.objects.get_or_create(
            device = projector,
            reporter = sobczyk,
            title = "Błędne wyswietlanie kolorów",
            description = "Shift w stronę zielonego",
            status = DeviceReportStatus.OPEN,
            created_at = reference_date + datetime.timedelta(-7),
        )

        _, _ = DeviceRepair.objects.get_or_create(
            device = projector,
            repair_start = reference_date + datetime.timedelta(-1),
            repair_end = reference_date + datetime.timedelta(10),
            title = "Błędne wyswietlanie kolorów",
            description = "Shift w stronę zielonego"
        )

        DeviceLocation.objects.get_or_create(
            name = "Sala 131",
            address = address1,
            device = projector
        )