from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count
from django.db.models.functions import Lower
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from InventoryManager.access import admin_required, employee_for, is_admin
from InventoryManager.forms import (
    AdminUserCreateForm,
    AdminUserUpdateForm,
    CategoryForm,
    CategoryListForm,
    DeviceCloneForm,
    DeviceForm,
    DeviceListForm,
    DeviceReportForm,
)
from InventoryManager.models import (
    Category,
    Device,
    DeviceLease,
    DeviceReport,
    DeviceReportStatus,
)

User = get_user_model()


@login_required
def index(request):
    return render(request, "index.html")


@admin_required
@require_http_methods(["GET"])
def user_list(request):
    users = User.objects.select_related("employee").order_by(Lower("username"), "pk")
    page = Paginator(users, 25).get_page(request.GET.get("page"))
    return render(
        request,
        "users/list.html",
        {"users": page, "page_obj": page},
    )


@admin_required
@require_http_methods(["GET", "POST"])
def user_create(request):
    form = AdminUserCreateForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save()
        messages.success(request, f"Utworzono konto „{user.username}”.")
        return redirect("user_list")
    return render(
        request,
        "users/form.html",
        {"form": form, "title": "Dodaj użytkownika"},
    )


@admin_required
@require_http_methods(["GET", "POST"])
def user_update(request, pk):
    target_user = get_object_or_404(User.objects.select_related("employee"), pk=pk)
    form = AdminUserUpdateForm(
        request.POST if request.method == "POST" else None,
        instance=target_user,
        acting_user=request.user,
    )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            target_user = form.save()
        messages.success(request, f"Zapisano konto „{target_user.username}”.")
        return redirect("user_list")
    return render(
        request,
        "users/form.html",
        {"form": form, "title": f"Edytuj konto „{target_user.username}”"},
    )


@admin_required
@require_http_methods(["GET"])
def category_list(request):
    form_data = request.GET.copy()
    form_data["per_page"] = form_data.get("per_page") or "25"
    form = CategoryListForm(form_data)
    categories = Category.objects.order_by(Lower("name"), "pk")
    if form.is_valid():
        filters = form.cleaned_data
        if filters["q"]:
            categories = categories.filter(name__icontains=filters["q"])
        if filters["sort"] == "-name":
            categories = categories.order_by(Lower("name").desc(), "pk")
    else:
        categories = categories.none()
    page = Paginator(categories, form.cleaned_data.get("per_page", 25)).get_page(
        request.GET.get("page")
    )
    return render(
        request,
        "categories/list.html",
        {
            "categories": page,
            "page_obj": page,
            "filter_form": form,
            "filters_active": bool(request.GET.get("q")),
        },
    )


@admin_required
@require_http_methods(["GET", "POST"])
def category_create(request):
    form = CategoryForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        category = form.save()
        messages.success(request, f"Dodano kategorię „{category.name}”.")
        return redirect("category_list")
    return render(
        request, "categories/form.html", {"form": form, "title": "Dodaj kategorię"}
    )


@admin_required
@require_http_methods(["GET", "POST"])
def category_update(request, pk):
    category = get_object_or_404(Category, pk=pk)
    form = CategoryForm(
        request.POST if request.method == "POST" else None, instance=category
    )
    if request.method == "POST" and form.is_valid():
        category = form.save()
        messages.success(request, f"Zapisano kategorię „{category.name}”.")
        return redirect("category_list")
    return render(
        request, "categories/form.html", {"form": form, "title": "Edytuj kategorię"}
    )


@admin_required
@require_http_methods(["GET", "POST"])
def category_delete(request, pk):
    with transaction.atomic():
        categories = Category.objects.all()
        if request.method == "POST":
            categories = categories.select_for_update()
        category = get_object_or_404(categories, pk=pk)
        in_use = (
            category.device_set.exists()
            or category.devicetemplate_set.exists()
            or category.parametertemplate_set.exists()
        )
        if request.method == "POST" and not in_use:
            name = category.name
            category.delete()
            messages.success(request, f"Usunięto kategorię „{name}”.")
            return redirect("category_list")
        return render(
            request,
            "categories/confirm_delete.html",
            {
                "category": category,
                "in_use": in_use,
            },
            status=409 if request.method == "POST" else 200,
        )


@login_required
@require_http_methods(["GET"])
def device_list(request):
    form_data = request.GET.copy()
    form_data["per_page"] = form_data.get("per_page") or "25"
    visible_devices = Device.objects.visible_to(request.user)
    user_is_admin = is_admin(request.user)
    categories_queryset = (
        None
        if user_is_admin
        else Category.objects.filter(device__in=visible_devices)
        .distinct()
        .order_by("name", "pk")
    )
    form = DeviceListForm(form_data, categories_queryset=categories_queryset)
    devices = (
        visible_devices.select_related("category", "responsible_employee")
        .prefetch_related("components")
        .order_by(Lower("name"), "pk")
    )
    if form.is_valid():
        filters = form.cleaned_data
        if filters["q"]:
            devices = devices.filter(name__icontains=filters["q"])
        if filters["category"]:
            devices = devices.filter(category=filters["category"])
        if filters["components"]:
            devices = devices.filter(
                components__isnull=filters["components"] == "no"
            ).distinct()
        ordering = {
            "name": [Lower("name"), "pk"],
            "-name": [Lower("name").desc(), "pk"],
            "category": [Lower("category__name"), Lower("name"), "pk"],
            "-category": [Lower("category__name").desc(), Lower("name"), "pk"],
        }
        devices = devices.order_by(*ordering[filters["sort"] or "name"])
    else:
        devices = devices.none()
    page = Paginator(devices, form.cleaned_data.get("per_page", 25)).get_page(
        request.GET.get("page")
    )
    visible_component_ids = set()
    if not user_is_admin:
        component_ids = {
            component.pk for device in page for component in device.components.all()
        }
        if component_ids:
            visible_component_ids = set(
                visible_devices.filter(pk__in=component_ids).values_list(
                    "pk", flat=True
                )
            )
    return render(
        request,
        "devices/list.html",
        {
            "devices": page,
            "page_obj": page,
            "filter_form": form,
            "filters_active": any(
                request.GET.get(key) for key in ("q", "category", "components")
            ),
            "visible_component_ids": visible_component_ids,
        },
    )


@login_required
@require_http_methods(["GET"])
def device_detail(request, pk):
    visible_devices = Device.objects.visible_to(request.user)
    device = get_object_or_404(
        visible_devices.select_related("category", "responsible_employee"), pk=pk
    )
    components = list(
        device.components.select_related("category").order_by("name", "pk")
    )
    if is_admin(request.user):
        visible_component_ids = {component.pk for component in components}
    else:
        component_ids = [component.pk for component in components]
        visible_component_ids = (
            set(
                visible_devices.filter(pk__in=component_ids).values_list(
                    "pk", flat=True
                )
            )
            if component_ids
            else set()
        )
    employee = employee_for(request.user)
    can_report = (
        employee is not None
        and Device.objects.assigned_to(employee).filter(pk=device.pk).exists()
    )
    return render(
        request,
        "devices/detail.html",
        {
            "device": device,
            "components": components,
            "visible_component_ids": visible_component_ids,
            "parent_devices": visible_devices.filter(components=device).order_by(
                "name", "pk"
            ),
            "can_report": can_report,
        },
    )


@admin_required
@require_http_methods(["GET", "POST"])
def device_create(request):
    form = DeviceForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            device = form.save()
        messages.success(request, f"Dodano urządzenie „{device.name}”.")
        return redirect("device_detail", pk=device.pk)
    return render(
        request, "devices/form.html", {"form": form, "title": "Dodaj urządzenie"}
    )


@admin_required
@require_http_methods(["GET", "POST"])
def device_update(request, pk):
    device = get_object_or_404(Device, pk=pk)
    form = DeviceForm(
        request.POST if request.method == "POST" else None, instance=device
    )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            device = form.save()
        messages.success(request, f"Zapisano urządzenie „{device.name}”.")
        return redirect("device_detail", pk=device.pk)
    return render(
        request, "devices/form.html", {"form": form, "title": "Edytuj urządzenie"}
    )


@admin_required
@require_http_methods(["GET", "POST"])
def device_clone(request, pk):
    device = get_object_or_404(Device, pk=pk)
    form = DeviceCloneForm(
        request.POST if request.method == "POST" else None,
        initial={"name": f"{device.name} (kopia)"},
    )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            copy = device.clone(name=form.cleaned_data["name"])
        messages.success(
            request, f"Utworzono kopię urządzenia. Nowe urządzenie: „{copy.name}”."
        )
        return redirect("device_detail", pk=copy.pk)
    return render(
        request,
        "devices/clone_form.html",
        {
            "form": form,
            "device": device,
            "has_parameters": device.parameters.exists(),
            "title": f"Utwórz kopię urządzenia „{device.name}”",
        },
    )


@admin_required
@require_http_methods(["GET", "POST"])
def device_delete(request, pk):
    with transaction.atomic():
        devices = Device.objects.all()
        if request.method == "POST":
            devices = devices.select_for_update()
        device = get_object_or_404(devices, pk=pk)
        protected_records = {
            "Przydziały": device.devicelease_set.count(),
            "Naprawy": device.devicerepair_set.count(),
            "Lokalizacje": device.devicelocation_set.count(),
            "Zgłoszenia": device.devicereport_set.count(),
        }
        in_use = any(protected_records.values())
        if request.method == "POST" and not in_use:
            name = device.name
            device.delete()
            messages.success(request, f"Usunięto urządzenie „{name}”.")
            return redirect("device_list")
        return render(
            request,
            "devices/confirm_delete.html",
            {
                "device": device,
                "in_use": in_use,
                "parent_devices": Device.objects.filter(components=device).order_by(
                    "name", "pk"
                ),
                "related_records": {
                    **protected_records,
                    "Parametry": device.parameters.count(),
                },
            },
            status=409 if request.method == "POST" else 200,
        )


@login_required
@require_http_methods(["GET"])
def my_devices(request):
    employee = employee_for(request.user)
    items = []
    if employee is not None:
        today = timezone.localdate()
        candidates = (
            DeviceLease.objects.filter(
                lessee_employee=employee,
                lease_start__lte=today,
                lease_end__gte=today,
            )
            .select_related("device__category")
            .order_by("device_id", "-lease_end", "-pk")
        )
        # One lease per device, even with overlapping leases: keep the one ending last.
        active_leases = {}
        for lease in candidates:
            active_leases.setdefault(lease.device_id, lease)

        responsible_devices = {
            device.pk: device
            for device in Device.objects.filter(
                responsible_employee=employee
            ).select_related("category")
        }

        all_device_ids = set(active_leases) | set(responsible_devices)
        open_counts = (
            dict(
                DeviceReport.objects.filter(
                    reporter=employee,
                    status=DeviceReportStatus.OPEN,
                    device_id__in=all_device_ids,
                )
                .values_list("device_id")
                .annotate(n=Count("pk"))
            )
            if all_device_ids
            else {}
        )

        for device_id in all_device_ids:
            lease = active_leases.get(device_id)
            is_leased = lease is not None
            is_responsible = device_id in responsible_devices
            device = lease.device if is_leased else responsible_devices[device_id]
            if is_leased and is_responsible:
                role_label = "Użytkownik i odpowiedzialny"
            elif is_leased:
                role_label = "Użytkownik"
            else:
                role_label = "Odpowiedzialny"
            items.append(
                {
                    "device": device,
                    "lease": lease,
                    "role_label": role_label,
                    "open_reports": open_counts.get(device_id, 0),
                }
            )
        items.sort(key=lambda row: (row["device"].name.lower(), row["device"].pk))
    return render(
        request,
        "devices/my_devices.html",
        {"employee": employee, "items": items},
    )


@login_required
@require_http_methods(["GET", "POST"])
def report_device_problem(request, pk):
    employee = employee_for(request.user)
    # 404 for everything but a device leased to or managed by this employee
    device = get_object_or_404(Device.objects.assigned_to(employee), pk=pk)
    if request.method == "POST":
        form = DeviceReportForm(request.POST)
        if form.is_valid():
            report = form.save(commit=False)
            report.device = device
            report.reporter = employee
            report.save()
            messages.success(
                request, f"Zgłoszono problem z urządzeniem „{device.name}”."
            )
            return redirect("my_devices")
    else:
        form = DeviceReportForm()
    return render(request, "devices/report_form.html", {"form": form, "device": device})
