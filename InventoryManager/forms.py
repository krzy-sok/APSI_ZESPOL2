from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Q
from django.db.models.functions import Lower

from InventoryManager.access import employee_for, is_admin
from InventoryManager.models import (
    Category,
    Device,
    DeviceReport,
    DeviceTemplate,
    Employee,
)

User = get_user_model()

PAGE_SIZE_CHOICES = [(size, str(size)) for size in (10, 25, 50, 100)]
ROLE_CHOICES = [
    ("user", "Użytkownik"),
    ("admin", "Administrator"),
]


class CategoryListForm(forms.Form):
    q = forms.CharField(label="Szukaj po nazwie", required=False, max_length=200)
    sort = forms.ChoiceField(
        label="Sortowanie",
        required=False,
        choices=[("name", "Nazwa A–Z"), ("-name", "Nazwa Z–A")],
    )
    per_page = forms.TypedChoiceField(
        label="Elementów na stronie",
        choices=PAGE_SIZE_CHOICES,
        coerce=int,
        required=False,
        empty_value=25,
        initial=25,
    )


class DeviceListForm(forms.Form):
    q = forms.CharField(label="Szukaj po nazwie", required=False, max_length=200)
    category = forms.ModelChoiceField(
        label="Kategoria",
        queryset=Category.objects.none(),
        required=False,
        empty_label="Wszystkie kategorie",
    )
    components = forms.ChoiceField(
        label="Komponenty",
        required=False,
        choices=[
            ("", "Wszystkie"),
            ("yes", "Z komponentami"),
            ("no", "Bez komponentów"),
        ],
    )
    sort = forms.ChoiceField(
        label="Sortowanie",
        required=False,
        choices=[
            ("name", "Nazwa A–Z"),
            ("-name", "Nazwa Z–A"),
            ("category", "Kategoria A–Z"),
            ("-category", "Kategoria Z–A"),
        ],
    )
    per_page = forms.TypedChoiceField(
        label="Elementów na stronie",
        choices=PAGE_SIZE_CHOICES,
        coerce=int,
        required=False,
        empty_value=25,
        initial=25,
    )

    def __init__(self, *args, categories_queryset=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = (
            categories_queryset
            if categories_queryset is not None
            else Category.objects.order_by("name", "pk")
        )


class DeviceCloneForm(forms.Form):
    """Only the name comes from the user for now. Device.clone() sets the rest."""

    name = forms.CharField(label="Nazwa kopii")


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name"]
        labels = {
            "name": "Nazwa",
        }


class DeviceComponentChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.name} — {obj.category.name}"


class DeviceForm(forms.ModelForm):
    components = DeviceComponentChoiceField(
        queryset=Device.objects.none(),
        required=False,
        label="Komponenty",
        widget=forms.CheckboxSelectMultiple(),
        help_text="Najpierw dodaj komponent jako osobne urządzenie.",
    )

    class Meta:
        model = Device
        fields = [
            "name",
            "category",
            "template",
            "responsible_employee",
            "components",
        ]
        labels = {
            "name": "Nazwa",
            "category": "Kategoria",
            "template": "Szablon",
            "responsible_employee": "Osoba odpowiedzialna",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.order_by("name", "pk")
        self.fields["template"].queryset = DeviceTemplate.objects.order_by("name", "pk")
        self.fields["responsible_employee"].queryset = Employee.objects.order_by(
            Lower("name"), "pk"
        )
        self.fields["responsible_employee"].empty_label = "Brak"
        components = Device.objects.select_related("category").order_by("name", "pk")
        if self.instance.pk:
            components = components.exclude(pk=self.instance.pk)
        self.fields["components"].queryset = components

    def clean(self):
        cleaned_data = super().clean()
        components = cleaned_data.get("components")

        if self.instance.pk and components is not None:
            # Follow existing component links to reject both direct and nested cycles.
            pending = {device.pk for device in components}
            visited = set()
            while pending:
                if self.instance.pk in pending:
                    self.add_error(
                        "components",
                        "Urządzenie nie może zawierać siebie, także pośrednio.",
                    )
                    break
                visited.update(pending)
                descendants = Device.objects.filter(pk__in=pending).values_list(
                    "components__pk", flat=True
                )
                pending = {pk for pk in descendants if pk is not None} - visited
        return cleaned_data


class DeviceReportForm(forms.ModelForm):
    """Only title and description come from the user; the view sets the rest."""

    class Meta:
        model = DeviceReport
        fields = ["title", "description"]


class AdminUserCreateForm(UserCreationForm):
    role = forms.ChoiceField(label="Rola", choices=ROLE_CHOICES, initial="user")
    employee = forms.ModelChoiceField(
        queryset=Employee.objects.none(),
        required=False,
        label="Powiązany pracownik",
        empty_label="Brak powiązania",
        help_text="Opcjonalnie powiąż konto z pracownikiem z rejestru.",
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["employee"].queryset = Employee.objects.filter(
            account__isnull=True
        ).order_by(Lower("name"), "pk")

    def save(self, commit=True):
        user = super().save(commit=False)
        is_admin_role = self.cleaned_data["role"] == "admin"
        user.is_staff = is_admin_role
        user.is_superuser = is_admin_role
        if commit:
            user.save()
            employee = self.cleaned_data.get("employee")
            if employee is not None:
                employee.account = user
                employee.save(update_fields=["account"])
        return user


class AdminUserUpdateForm(forms.ModelForm):
    role = forms.ChoiceField(label="Rola", choices=ROLE_CHOICES)
    employee = forms.ModelChoiceField(
        queryset=Employee.objects.none(),
        required=False,
        label="Powiązany pracownik",
        empty_label="Brak powiązania",
    )

    class Meta:
        model = User
        fields = ["username", "is_active"]
        labels = {
            "username": "Nazwa użytkownika",
            "is_active": "Konto aktywne",
        }

    def __init__(self, *args, acting_user=None, **kwargs):
        self.acting_user = acting_user
        super().__init__(*args, **kwargs)
        self.fields["role"].initial = "admin" if is_admin(self.instance) else "user"
        self.fields["employee"].queryset = Employee.objects.filter(
            Q(account__isnull=True) | Q(account=self.instance)
        ).order_by(Lower("name"), "pk")
        self.fields["employee"].initial = employee_for(self.instance)

    def clean(self):
        cleaned_data = super().clean()
        if self.acting_user is not None and self.instance.pk == self.acting_user.pk:
            if cleaned_data.get("role") != "admin":
                self.add_error(
                    "role",
                    "Nie możesz odebrać uprawnień administratora własnemu kontu.",
                )
            if not cleaned_data.get("is_active"):
                self.add_error(
                    "is_active",
                    "Nie możesz dezaktywować własnego konta.",
                )
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        is_admin_role = self.cleaned_data["role"] == "admin"
        user.is_staff = is_admin_role
        user.is_superuser = is_admin_role
        if commit:
            user.save()
            selected = self.cleaned_data.get("employee")
            current = Employee.objects.filter(account=user)
            if selected is None:
                current.update(account=None)
            else:
                current.exclude(pk=selected.pk).update(account=None)
                selected.account = user
                selected.save(update_fields=["account"])
        return user
