from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from InventoryManager.models import (
    Category,
    DeviceTemplate,
    Parameter,
    ParameterTemplate,
)


class ParameterDefinitionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(username="tester")
        cls.category = Category.objects.create(name="Komputery")
        cls.model = DeviceTemplate.objects.create(name="Laptop", category=cls.category)
        cls.other = DeviceTemplate.objects.create(name="Desktop", category=cls.category)

    def setUp(self):
        self.client.force_login(self.user)

    def url(self, action, parameter=None, model=None):
        args = [(model or self.model).pk]
        if parameter:
            args.append(parameter.pk)
        return reverse(f"parameter_{action}", args=args)

    def data(self, **overrides):
        return {
            "name": "RAM",
            "parameter_type": "number",
            "unit": "GB",
            "default_value": "16",
            "required_parameter": "on",
            **overrides,
        }

    def create(self):
        response = self.client.post(self.url("create"), self.data())
        self.assertRedirects(response, reverse("template_detail", args=[self.model.pk]))
        return ParameterTemplate.objects.get(name="RAM")

    def test_model_create_and_detail(self):
        response = self.client.post(
            reverse("template_create"),
            {"name": "Monitor", "category": self.category.pk, "is_active": "on"},
        )
        model = DeviceTemplate.objects.get(name="Monitor")
        self.assertRedirects(response, reverse("template_detail", args=[model.pk]))
        self.assertContains(self.client.get(reverse("template_list")), "Monitor")

    def test_create_definition_and_render(self):
        parameter = self.create()
        self.assertEqual(parameter.allowed_category, self.category)
        self.assertEqual(parameter.default_value, "16")
        self.assertEqual(parameter.unit, "GB")
        self.assertEqual(parameter.parameter_type, "number")
        self.assertTrue(
            self.model.mandatory_parameters.filter(pk=parameter.pk).exists()
        )
        self.assertTrue(self.model.allowed_parameters.filter(pk=parameter.pk).exists())
        self.assertFalse(self.other.allowed_parameters.exists())
        response = self.client.get(reverse("template_detail", args=[self.model.pk]))
        for value in ("RAM", "GB", "16", "Liczba"):
            self.assertContains(response, value)

    def test_edit_required_to_optional(self):
        parameter = self.create()
        response = self.client.post(
            self.url("update", parameter),
            self.data(name="Pamięć", default_value="32", required_parameter=""),
        )
        self.assertRedirects(response, reverse("template_detail", args=[self.model.pk]))
        parameter.refresh_from_db()
        self.assertEqual(parameter.name, "Pamięć")
        self.assertEqual(parameter.default_value, "32")
        self.assertFalse(self.model.mandatory_parameters.exists())
        self.assertTrue(self.model.allowed_parameters.filter(pk=parameter.pk).exists())

    def test_validation(self):
        self.create()
        for overrides, field in [
            ({"name": "ram"}, "name"),
            ({"name": "CPU", "default_value": "abc"}, "default_value"),
            ({"name": "CPU", "default_value": "NaN"}, "default_value"),
            ({"name": "CPU", "parameter_type": "invalid"}, "parameter_type"),
            ({"name": ""}, "name"),
        ]:
            response = self.client.post(self.url("create"), self.data(**overrides))
            self.assertIn(field, response.context["form"].errors)
        self.assertEqual(ParameterTemplate.objects.count(), 1)

    def test_optional_text_blank_unit_default(self):
        response = self.client.post(
            self.url("create"),
            self.data(
                name="Numer seryjny",
                parameter_type="text",
                unit="",
                default_value="",
                required_parameter="",
            ),
        )
        self.assertRedirects(response, reverse("template_detail", args=[self.model.pk]))
        self.assertFalse(self.model.mandatory_parameters.exists())

    def test_delete_only_post_and_scoped(self):
        parameter = self.create()
        self.assertEqual(
            self.client.get(self.url("delete", parameter)).status_code, 200
        )
        self.assertEqual(
            self.client.post(self.url("delete", parameter, self.other)).status_code, 404
        )
        self.assertEqual(
            self.client.post(
                self.url("update", parameter, self.other), self.data()
            ).status_code,
            404,
        )
        self.assertTrue(ParameterTemplate.objects.filter(pk=parameter.pk).exists())
        self.assertRedirects(
            self.client.post(self.url("delete", parameter)),
            reverse("template_detail", args=[self.model.pk]),
        )
        self.assertFalse(ParameterTemplate.objects.filter(pk=parameter.pk).exists())
        self.assertFalse(self.model.mandatory_parameters.exists())

    def test_delete_preserves_shared_definition_and_values(self):
        parameter = self.create()
        self.other.allowed_parameters.add(parameter)
        value = Parameter.objects.create(template=parameter, value="8")
        self.client.post(self.url("delete", parameter))
        self.assertFalse(self.model.allowed_parameters.exists())
        self.assertTrue(self.other.allowed_parameters.filter(pk=parameter.pk).exists())
        self.assertTrue(Parameter.objects.filter(pk=value.pk).exists())

    def test_login_csrf_methods(self):
        parameter = self.create()
        anon = Client()
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.user)
        for action, args in [
            ("create", None),
            ("update", parameter),
            ("delete", parameter),
        ]:
            url = self.url(action, args)
            self.assertEqual(anon.get(url).status_code, 302)
            self.assertEqual(csrf.post(url, self.data()).status_code, 403)
            self.assertEqual(self.client.put(url).status_code, 405)
