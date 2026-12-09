from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count
from django.db.models.functions import Lower
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .access import employee_for
from .forms import (
    CategoryForm,
    CategoryListForm,
    DeviceForm,
    DeviceListForm,
    DeviceReportForm,
)
from .models import Category, Device, DeviceLease, DeviceReport, DeviceReportStatus


@login_required
def index(request):
    return render(request, "index.html")


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("home")

    form = UserCreationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("login")
    return render(request, "register.html", {"form": form})


@login_required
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


@login_required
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


@login_required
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


@login_required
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
    form = DeviceListForm(form_data)
    devices = (
        Device.objects.select_related("category")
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
        },
    )


@login_required
@require_http_methods(["GET"])
def device_detail(request, pk):
    device = get_object_or_404(Device.objects.select_related("category"), pk=pk)
    return render(
        request,
        "devices/detail.html",
        {
            "device": device,
            "components": device.components.select_related("category").order_by(
                "name", "pk"
            ),
            "parent_devices": Device.objects.filter(components=device).order_by(
                "name", "pk"
            ),
        },
    )


@login_required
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


@login_required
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


@login_required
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
    leases = []
    if employee is not None:
        today = timezone.localdate()
        candidates = (
            DeviceLease.objects.filter(
                lessee_employee=employee,
                lease_start__lte=today,
                lease_end__gte=today,
            )
            .select_related("device__category")
            .order_by(Lower("device__name"), "device_id", "-lease_end", "-pk")
        )
        # One row per device, even with overlapping leases: keep the one ending last.
        seen = set()
        for lease in candidates:
            if lease.device_id not in seen:
                seen.add(lease.device_id)
                leases.append(lease)
        # Open reports of this employee per device: one query for the whole page.
        open_counts = dict(
            DeviceReport.objects.filter(
                reporter=employee,
                status=DeviceReportStatus.OPEN,
                device_id__in=seen,
            )
            .values_list("device_id")
            .annotate(n=Count("pk"))
        )
        for lease in leases:
            lease.open_reports = open_counts.get(lease.device_id, 0)
    return render(
        request,
        "devices/my_devices.html",
        {"employee": employee, "leases": leases},
    )


@login_required
@require_http_methods(["GET", "POST"])
def report_device_problem(request, pk):
    employee = employee_for(request.user)
    # 404 for everything but a device currently leased to this employee
    device = get_object_or_404(Device.objects.leased_to(employee), pk=pk)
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
