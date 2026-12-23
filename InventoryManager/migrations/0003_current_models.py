import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("InventoryManager", "0002_remove_category_allowed_sub_components")]
    operations = (
        [
            migrations.AddField(
                model_name=name,
                name="description",
                field=models.CharField(default=""),
                preserve_default=False,
            )
            for name in ("category", "device", "devicetemplate", "parametertemplate")
        ]
        + [
            migrations.AddField(
                model_name="parametertemplate",
                name="parameter_type",
                field=models.CharField(
                    choices=[("text", "Text"), ("number", "Number")], default="number"
                ),
            ),
            migrations.AddField(
                model_name="parametertemplate",
                name="default_value",
                field=models.CharField(blank=True, default=""),
            ),
            migrations.AlterField(
                model_name="parametertemplate",
                name="unit",
                field=models.CharField(blank=True),
            ),
        ]
        + [
            migrations.AlterField(
                model_name=name,
                name="device",
                field=models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    to="InventoryManager.device",
                ),
            )
            for name in ("devicelocation", "devicerepair", "devicelease")
        ]
        + [
            migrations.AlterField(
                model_name="devicelease",
                name=f"lessee_{name}",
                field=models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    to=f"InventoryManager.{name}",
                    null=True,
                    blank=True,
                ),
            )
            for name in ("employee", "company")
        ]
    )
