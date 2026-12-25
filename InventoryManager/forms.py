from decimal import Decimal, InvalidOperation

from django import forms
from django.db.models import Q

from .models import Category, Device, DeviceReport, DeviceTemplate, ParameterTemplate, ParameterType

PAGE_SIZE_CHOICES = [(size, str(size)) for size in (10, 25, 50, 100)]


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


class DeviceListForm(CategoryListForm):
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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.order_by("name", "pk")
        self.order_fields(["q", "category", "components", "sort", "per_page"])


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "description"]
        labels = {"name": "Nazwa", "description": "Opis"}
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["description"].required = False


class DeviceTemplateForm(forms.ModelForm):
    class Meta:
        model = DeviceTemplate
        fields = [
            "name",
            "description",
            "category",
            "is_active",
            "mandatory_components",
            "allowed_components",
        ]
        labels = {
            "name": "Nazwa",
            "description": "Opis",
            "category": "Kategoria",
            "is_active": "Aktywny",
            "mandatory_components": "Obowiązkowe modele komponentów",
            "allowed_components": "Dodatkowe dozwolone modele komponentów",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "mandatory_components": forms.CheckboxSelectMultiple(),
            "allowed_components": forms.CheckboxSelectMultiple(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["description"].required = False
        for field in ("mandatory_components", "allowed_components"):
            self.fields[field].queryset = DeviceTemplate.objects.exclude(
                pk=self.instance.pk
            ).order_by("name", "pk")
        self.fields["category"].queryset = Category.objects.order_by("name", "pk")

    def clean(self):
        data = super().clean()
        category = data.get("category")
        if self.instance.pk and category and category.pk != self.instance.category_id:
            if (
                self.instance.device_set.exists()
                or self.instance.allowed_parameters.exists()
                or self.instance.mandatory_parameters.exists()
            ):
                self.add_error(
                    "category",
                    "Nie można zmienić kategorii modelu używanego przez urządzenia lub definicje parametrów.",
                )
        if (
            self.instance.pk
            and data.get("allowed_components") is not None
            and data.get("mandatory_components") is not None
        ):
            allowed = {obj.pk for obj in data["allowed_components"]} | {
                obj.pk for obj in data["mandatory_components"]
            }
            required = {obj.pk for obj in data["mandatory_components"]}
            for device in self.instance.device_set.prefetch_related("components"):
                actual = {part.template_id for part in device.components.all()}
                if not actual <= allowed or not required <= actual:
                    self.add_error(
                        None,
                        f"Zmiana komponentów narusza konfigurację urządzenia „{device.name}”.",
                    )
                    break
        return data


class DeviceComponentChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.name} — {obj.template.name}"


class DeviceForm(forms.ModelForm):
    components = DeviceComponentChoiceField(
        queryset=Device.objects.none(),
        required=False,
        label="Komponenty",
        widget=forms.CheckboxSelectMultiple(),
        help_text="Wybierz istniejące urządzenia zgodne z dozwolonymi modelami komponentów.",
    )

    class Meta:
        model = Device
        fields = [
            "name",
            "description",
            "category",
            "template",
            "status",
            "can_be_leased",
            "can_be_repaired",
            "components",
        ]
        labels = {
            "name": "Nazwa",
            "description": "Opis",
            "category": "Kategoria",
            "template": "Szablon",
            "template": "Model urządzenia",
            "status": "Status",
            "can_be_leased": "Można wypożyczyć",
            "can_be_repaired": "Można naprawić",
        }
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["description"].required = False
        self.fields["category"].queryset = Category.objects.order_by("name", "pk")
        self.fields["template"].queryset = DeviceTemplate.objects.filter(
            Q(is_active=True) | Q(pk=self.instance.template_id)
        ).order_by("name", "pk")
        self.fields["components"].queryset = (
            Device.objects.select_related("template")
            .exclude(pk=self.instance.pk)
            .order_by("name", "pk")
        )

    def clean(self):
        data = super().clean()
        category, template, components = (
            data.get(key) for key in ("category", "template", "components")
        )
        if category and template and category.pk != template.category_id:
            self.add_error(
                "category", "Kategoria musi być zgodna z wybranym modelem urządzenia."
            )
        if template and components is not None:
            required = set(template.mandatory_components.values_list("pk", flat=True))
            allowed = required | set(
                template.allowed_components.values_list("pk", flat=True)
            )
            actual = {device.template_id for device in components}
            if actual - allowed:
                self.add_error(
                    "components", "Wybrano komponenty o niedozwolonym modelu."
                )
            elif required - actual:
                self.add_error(
                    "components", "Brakuje obowiązkowych komponentów modelu."
                )
        if self.instance.pk:
            if template and template.pk != self.instance.template_id:
                if self.instance.parameters.exists():
                    self.add_error(
                        "template",
                        "Nie można zmienić modelu urządzenia z zapisanymi parametrami.",
                    )
                for parent in Device.objects.filter(
                    components=self.instance
                ).select_related("template"):
                    allowed = set(
                        parent.template.allowed_components.values_list("pk", flat=True)
                    )
                    required = set(
                        parent.template.mandatory_components.values_list(
                            "pk", flat=True
                        )
                    )
                    actual = set(
                        parent.components.exclude(pk=self.instance.pk).values_list(
                            "template_id", flat=True
                        )
                    ) | {template.pk}
                    if not actual <= allowed | required or not required <= actual:
                        self.add_error(
                            "template",
                            f"Zmiana modelu narusza konfigurację urządzenia „{parent.name}”.",
                        )
                        break
            if components is not None:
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
        return data


class ParameterDefinitionForm(forms.ModelForm):
    required_parameter = forms.BooleanField(label="Obowiązkowy", required=False)

    class Meta:
        model = ParameterTemplate
        fields = [
            "name",
            "parameter_type",
            "unit",
            "required_parameter",
            "default_value",
            "description",
        ]
        labels = {
            "name": "Nazwa",
            "parameter_type": "Typ",
            "unit": "Jednostka",
            "default_value": "Wartość domyślna",
            "description": "Opis",
        }
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, device_template, **kwargs):
        super().__init__(*args, **kwargs)
        self.device_template = device_template
        if not self.instance.pk:
            self.instance.allowed_category = device_template.category
        for field in ("description", "unit", "default_value"):
            self.fields[field].required = False
        self.fields["parameter_type"].choices = [
            (ParameterType.TEXT, "Tekst"),
            (ParameterType.NUMBER, "Liczba"),
        ]
        if self.instance.pk:
            self.fields[
                "required_parameter"
            ].initial = device_template.mandatory_parameters.filter(
                pk=self.instance.pk
            ).exists()

    def clean(self):
        data = super().clean()
        name = data.get("name")
        related_models = DeviceTemplate.objects.filter(pk=self.device_template.pk)
        if self.instance.pk:
            related_models = DeviceTemplate.objects.filter(
                Q(pk=self.device_template.pk)
                | Q(allowed_parameters=self.instance)
                | Q(mandatory_parameters=self.instance)
            ).distinct()
        if (
            name
            and ParameterTemplate.objects.filter(
                Q(template_allowed_parameters__in=related_models)
                | Q(template_mandatory_parameters__in=related_models),
                name__iexact=name,
            )
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            self.add_error("name", "Model ma już parametr o tej nazwie.")
        if data.get("parameter_type") == ParameterType.NUMBER:
            value = data.get("default_value")
            if value:
                try:
                    if not Decimal(value).is_finite():
                        raise InvalidOperation
                except InvalidOperation:
                    self.add_error(
                        "default_value", "Podaj poprawną, skończoną liczbę (np. 12.5)."
                    )
            if self.instance.pk:
                for value in self.instance.parameter_set.values_list(
                    "value", flat=True
                ):
                    try:
                        if not Decimal(value).is_finite():
                            raise InvalidOperation
                    except InvalidOperation:
                        self.add_error(
                            "parameter_type",
                            "Istniejące wartości parametru nie są liczbami.",
                        )
                        break
        return data

      
class DeviceReportForm(forms.ModelForm):
    """Only title and description come from the user; the view sets the rest."""

    class Meta:
        model = DeviceReport
        fields = ["title", "description"]

