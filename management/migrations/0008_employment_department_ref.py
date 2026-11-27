"""登録済み部署と名称が一致する雇用情報に部署 ID を設定する。"""

import django.db.models.deletion
from django.db import migrations, models


def link_registered_departments(apps, schema_editor):
    department = apps.get_model("management", "Department")
    employment = apps.get_model("management", "EmploymentInfo")
    database = schema_editor.connection.alias
    for pk, name in department.objects.using(database).values_list("pk", "name"):
        employment.objects.using(database).filter(department=name).update(department_ref_id=pk)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0004_restore_employment_retention"),
        ("management", "0007_rename_employment_related_name_and_constraint"),
    ]

    operations = [
        migrations.AddField(
            model_name="employmentinfo", name="department_ref",
            field=models.ForeignKey(
                "management.Department", on_delete=django.db.models.deletion.PROTECT,
                null=True, blank=True, editable=False, verbose_name="部署マスター",
                db_column="department_id",
            ),
        ),
        migrations.RunPython(link_registered_departments, migrations.RunPython.noop),
    ]
