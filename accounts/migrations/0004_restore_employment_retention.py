"""U02 の承認まで社員側の従来の列を保持し、雇用情報の現行値で埋める。"""

from django.db import migrations, models


def copy_employment_values(apps, schema_editor):
    employee = apps.get_model("accounts", "Employee")
    employment = apps.get_model("management", "EmploymentInfo")
    database = schema_editor.connection.alias
    for row in employment.objects.using(database).iterator():
        employee.objects.using(database).filter(pk=row.employee_id).update(
            retained_department=row.department,
            retained_hire_date=row.hire_date,
            retained_retirement_date=row.leave_date,
        )


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_move_employment_fields_to_employmentinfo")]

    operations = [
        migrations.AddField(
            model_name="employee", name="retained_department",
            field=models.CharField(
                "部署（照合用）", max_length=100, blank=True, editable=False, db_column="department",
            ),
        ),
        migrations.AddField(
            model_name="employee", name="retained_hire_date",
            field=models.DateField(
                "入社日（照合用）", null=True, blank=True, editable=False, db_column="hire_date",
            ),
        ),
        migrations.AddField(
            model_name="employee", name="retained_retirement_date",
            field=models.DateField(
                "退職日（照合用）", null=True, blank=True, editable=False, db_column="retirement_date",
            ),
        ),
        migrations.RunPython(copy_employment_values, migrations.RunPython.noop),
    ]
