"""
URL configuration for APSI_Z2 project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from InventoryManager import views

urlpatterns = [
    path("", views.index, name="home"),
    path("schema-viewer/", include("schema_viewer.urls")),
    path("admin/", admin.site.urls),
    path(
        "user/login/",
        auth_views.LoginView.as_view(
            template_name="login.html", redirect_authenticated_user=True
        ),
        name="login",
    ),
    path("user/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("user/register/", views.register, name="register"),
    path("categories/", views.category_list, name="category_list"),
    path("categories/add/", views.category_create, name="category_create"),
    path("categories/<int:pk>/edit/", views.category_update, name="category_update"),
    path("categories/<int:pk>/delete/", views.category_delete, name="category_delete"),
    path("models/", views.template_list, name="template_list"),
    path("models/add/", views.template_form, name="template_create"),
    path("models/<int:pk>/", views.template_detail, name="template_detail"),
    path("models/<int:pk>/edit/", views.template_form, name="template_update"),
    path(
        "models/<int:pk>/parameters/add/", views.parameter_form, name="parameter_create"
    ),
    path(
        "models/<int:pk>/parameters/<int:parameter_pk>/edit/",
        views.parameter_form,
        name="parameter_update",
    ),
    path(
        "models/<int:pk>/parameters/<int:parameter_pk>/delete/",
        views.parameter_delete,
        name="parameter_delete",
    ),
    path("me/devices/", views.my_devices, name="my_devices"),
    path(
        "me/devices/<int:pk>/report/",
        views.report_device_problem,
        name="report_device_problem",
    ),
    path("devices/", views.device_list, name="device_list"),
    path("devices/add/", views.device_create, name="device_create"),
    path("devices/<int:pk>/", views.device_detail, name="device_detail"),
    path("devices/<int:pk>/edit/", views.device_update, name="device_update"),
    path("devices/<int:pk>/delete/", views.device_delete, name="device_delete")
]
