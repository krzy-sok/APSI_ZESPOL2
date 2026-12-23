from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from InventoryManager.models import Category, DeviceTemplate, ParameterTemplate


class CategoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(username="tester")
        cls.category = Category.objects.create(
            name="Komputery", description="Sprzęt IT"
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_list_renders_current_fields(self):
        response = self.client.get(reverse("category_list"))
        self.assertContains(response, self.category.name)
        self.assertContains(response, self.category.description)

    def test_create_and_update(self):
        response = self.client.post(
            reverse("category_create"), {"name": "Monitor", "description": "Ekrany"}
        )
        self.assertRedirects(response, reverse("category_list"))
        category = Category.objects.get(name="Monitor")
        response = self.client.post(
            reverse("category_update", args=[category.pk]),
            {"name": "Monitory", "description": "Nowy opis"},
        )
        self.assertRedirects(response, reverse("category_list"))
        category.refresh_from_db()
        self.assertEqual(category.name, "Monitory")
        self.assertEqual(category.description, "Nowy opis")

    def test_invalid_create(self):
        response = self.client.post(reverse("category_create"), {"name": ""})
        self.assertIn("name", response.context["form"].errors)
        self.assertEqual(Category.objects.count(), 1)

    def test_delete_unused_requires_post(self):
        url = reverse("category_delete", args=[self.category.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertTrue(Category.objects.filter(pk=self.category.pk).exists())
        self.assertRedirects(self.client.post(url), reverse("category_list"))
        self.assertFalse(Category.objects.filter(pk=self.category.pk).exists())

    def test_delete_blocks_model_and_parameter_usage(self):
        url = reverse("category_delete", args=[self.category.pk])
        template = DeviceTemplate.objects.create(name="PC", category=self.category)
        self.assertEqual(self.client.post(url).status_code, 409)
        template.delete()
        ParameterTemplate.objects.create(name="RAM", allowed_category=self.category)
        self.assertEqual(self.client.post(url).status_code, 409)

    def test_auth_csrf_missing_and_invalid_method(self):
        anonymous = Client()
        for name, args in [
            ("category_list", []),
            ("category_create", []),
            ("category_update", [self.category.pk]),
            ("category_delete", [self.category.pk]),
        ]:
            self.assertEqual(anonymous.get(reverse(name, args=args)).status_code, 302)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.user)
        self.assertEqual(
            csrf.post(reverse("category_create"), {"name": "X"}).status_code, 403
        )
        self.assertEqual(
            self.client.get(reverse("category_update", args=[999999])).status_code, 404
        )
        self.assertEqual(self.client.put(reverse("category_create")).status_code, 405)
