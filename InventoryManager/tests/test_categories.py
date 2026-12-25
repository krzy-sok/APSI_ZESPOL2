from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from InventoryManager.models import (
    Category,
    Device,
    DeviceTemplate,
    ParameterTemplate,
)


class CategoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(username="inventory_user")
        cls.category = Category.objects.create(name="Komputery", description="Sprzęt IT")
        cls.other_category = Category.objects.create(name="Karty graficzne")

    def setUp(self):
        self.client.force_login(self.user)

    def test_all_category_views_require_login(self):
        self.client.logout()
        urls = [
            reverse("category_list"),
            reverse("category_create"),
            reverse("category_update", args=[self.category.pk]),
            reverse("category_delete", args=[self.category.pk]),
        ]
        for url in urls:
            for method in (self.client.get, self.client.post):
                with self.subTest(url=url, method=method.__name__):
                    response = method(url)
                    self.assertRedirects(response, reverse("login") + f"?next={url}")
        self.assertEqual(Category.objects.count(), 2)
        
    def test_list_displays_categories(self):
        response = self.client.get(reverse("category_list"))
        self.assertContains(response, self.category.name)

        self.assertContains(response, self.category.description)
        self.assertContains(response, self.other_category.name)
        self.assertContains(
            response, reverse("category_update", args=[self.category.pk])
        )
      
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
    
    def test_delete_unused_requires_post(self):
        url = reverse("category_delete", args=[self.category.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertTrue(Category.objects.filter(pk=self.category.pk).exists())
        self.assertRedirects(self.client.post(url), reverse("category_list"))
        self.assertFalse(Category.objects.filter(pk=self.category.pk).exists())
    
    def test_empty_list_displays_message(self):
        Category.objects.all().delete()
        response = self.client.get(reverse("category_list"))
        self.assertContains(response, "Nie dodano jeszcze żadnych kategorii.")

    def test_create_page_renders_form_with_csrf(self):
        response = self.client.get(reverse("category_create"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "categories/form.html")
        self.assertContains(response, 'name="csrfmiddlewaretoken"')

    def test_create_saves_trimmed_name_and_redirects_to_list(self):
        response = self.client.post(
            reverse("category_create"),
            {"name": "  Stacje robocze  "},
            follow=True,
        )
        self.assertRedirects(response, reverse("category_list"))
        self.assertTrue(Category.objects.filter(name="Stacje robocze").exists())
        self.assertContains(response, "Dodano kategorię")
        self.assertContains(response, "Stacje robocze")

    def test_invalid_create_does_not_save_category(self):
        response = self.client.post(reverse("category_create"), {"name": "   "})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(Category.objects.count(), 2)

    def test_update_page_prefills_name(self):
        response = self.client.get(reverse("category_update", args=[self.category.pk]))
        self.assertEqual(response.context["form"].initial["name"], self.category.name)

    def test_update_renames_existing_category(self):
        template = DeviceTemplate.objects.create(
            name="Szablon PC", description="opis", category=self.category
        )
        device = Device.objects.create(
            name="Komputer biurowy",
            description="opis",
            category=self.category,
            template=template,
        )
        response = self.client.post(
            reverse("category_update", args=[self.category.pk]),
            {"name": "Stacje robocze"},
        )
        self.assertRedirects(response, reverse("category_list"))
        self.category.refresh_from_db()
        device.refresh_from_db()
        self.assertEqual(self.category.name, "Stacje robocze")
        self.assertEqual(device.category_id, self.category.pk)
        self.assertEqual(Category.objects.count(), 2)

    def test_invalid_update_preserves_name(self):
        response = self.client.post(
            reverse("category_update", args=[self.category.pk]), {"name": ""}
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.category.refresh_from_db()
        self.assertEqual(self.category.name, "Komputery")

    def test_delete_confirmation_does_not_delete(self):
        response = self.client.get(
            reverse("category_delete", args=[self.other_category.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Potwierdź usunięcie")
        self.assertTrue(Category.objects.filter(pk=self.other_category.pk).exists())

    def test_post_deletes_unused_category(self):
        response = self.client.post(
            reverse("category_delete", args=[self.other_category.pk]), follow=True
        )
        self.assertRedirects(response, reverse("category_list"))
        self.assertFalse(Category.objects.filter(pk=self.other_category.pk).exists())
        self.assertTrue(Category.objects.filter(pk=self.category.pk).exists())
        self.assertContains(response, "Usunięto kategorię")

    def test_delete_rechecks_device_usage_after_confirmation(self):
        url = reverse("category_delete", args=[self.category.pk])
        self.client.get(url)
        template = DeviceTemplate.objects.create(
            name="Szablon PC", description="opis", category=self.category
        )
        device = Device.objects.create(
            name="Komputer biurowy",
            description="opis",
            category=self.category,
            template=template,
        )
        response = self.client.post(url)
        self.assertEqual(response.status_code, 409)
        self.assertContains(response, "Nie można usunąć kategorii", status_code=409)
        self.assertTrue(Category.objects.filter(pk=self.category.pk).exists())
        self.assertTrue(Device.objects.filter(pk=device.pk).exists())

    def test_delete_blocks_categories_used_by_device_templates(self):
        template = DeviceTemplate.objects.create(
            name="Szablon GPU", description="opis", category=self.other_category
        )
        url = reverse("category_delete", args=[self.other_category.pk])
        page = self.client.get(url)
        self.assertContains(page, "Nie można usunąć kategorii")
        self.assertNotContains(page, "Potwierdź usunięcie")
        response = self.client.post(url)
        self.assertEqual(response.status_code, 409)
        self.assertTrue(Category.objects.filter(pk=self.other_category.pk).exists())
        self.assertTrue(DeviceTemplate.objects.filter(pk=template.pk).exists())

    def test_delete_blocks_categories_used_by_parameter_templates(self):
        param_template = ParameterTemplate.objects.create(
            name="Pamięć",
            description="Pojemność",
            unit="GB",
            allowed_category=self.other_category,
        )
        url = reverse("category_delete", args=[self.other_category.pk])
        page = self.client.get(url)
        self.assertContains(page, "Nie można usunąć kategorii")
        self.assertNotContains(page, "Potwierdź usunięcie")
        response = self.client.post(url)
        self.assertEqual(response.status_code, 409)
        self.assertTrue(Category.objects.filter(pk=self.other_category.pk).exists())
        self.assertTrue(ParameterTemplate.objects.filter(pk=param_template.pk).exists())

    def test_missing_category_returns_404(self):
        for name in ("category_update", "category_delete"):
            for method in (self.client.get, self.client.post):
                with self.subTest(name=name, method=method.__name__):
                    response = method(reverse(name, args=[999999]))
                    self.assertEqual(response.status_code, 404)

    def test_unsupported_methods_are_rejected(self):
        self.assertEqual(self.client.post(reverse("category_list")).status_code, 405)
        for name, args in (
            ("category_create", []),
            ("category_update", [self.category.pk]),
            ("category_delete", [self.category.pk]),
        ):
            with self.subTest(name=name):
                response = self.client.delete(reverse(name, args=args))
                self.assertEqual(response.status_code, 405)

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
