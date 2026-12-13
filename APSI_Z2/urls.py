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
from django.urls import path
from schema_viewer.views import IndexView as SchemaIndexView
from schema_viewer.views import SchemaView

from InventoryManager import views
from InventoryManager.access import admin_required

urlpatterns = [
    path("", views.index, name="home"),
    path("schema-viewer/", admin_required(SchemaIndexView.as_view())),
    path("schema-viewer/schema/", admin_required(SchemaView.as_view())),
    path("admin/", admin.site.urls),
    path(
        "user/login/",
        auth_views.LoginView.as_view(
            template_name="login.html", redirect_authenticated_user=True
        ),
        name="login",
    ),
    path("user/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("users/", views.user_list, name="user_list"),
    path("users/add/", views.user_create, name="user_create"),
    path("users/<int:pk>/edit/", views.user_update, name="user_update"),
    path("categories/", views.category_list, name="category_list"),
    path("categories/add/", views.category_create, name="category_create"),
    path("categories/<int:pk>/edit/", views.category_update, name="category_update"),
    path("categories/<int:pk>/delete/", views.category_delete, name="category_delete"),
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
    path("devices/<int:pk>/clone/", views.device_clone, name="device_clone"),
    path("devices/<int:pk>/delete/", views.device_delete, name="device_delete"),
]
