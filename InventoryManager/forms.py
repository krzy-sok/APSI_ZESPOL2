from django import forms

from .models import Category, Device, DeviceReport, DeviceTemplate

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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.order_by("name", "pk")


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
        fields = ["name", "category", "template", "components"]
        labels = {
            "name": "Nazwa",
            "category": "Kategoria",
            "template": "Szablon",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.order_by("name", "pk")
        self.fields["template"].queryset = DeviceTemplate.objects.order_by("name", "pk")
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
