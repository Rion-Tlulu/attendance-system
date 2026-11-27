"""部署名・入社日・退職日の二重保持を解消する（正本を management.EmploymentInfo に一本化）。

これまで同じ情報を accounts_employee（department・hire_date・retirement_date）と
management_employmentinfo（department・hire_date・leave_date）の両方に持っていた。
アプリは雇用情報がある社員では EmploymentInfo の値を使っていたため、その動作を変えずに
Employee 側の列を削除する。

1. 雇用情報がない社員で、Employee 側に値がある場合は、その値で EmploymentInfo を作成する。
2. 雇用情報がある社員で、Employee 側の値（空でないもの）が EmploymentInfo と異なる場合は、
   削除される旧値を操作履歴（auditlog）に記録する。EmploymentInfo の値は変更しない。
3. Employee 側の3列を削除する。

取り消し（migrate accounts 0002）では列を作り直し、EmploymentInfo の値を書き戻す。
適用前に必ずバックアップを取ること（docs/operations.md）。
"""

from django.db import migrations

LEGACY_TO_EMPLOYMENT = {
    "department": "department",
    "hire_date": "hire_date",
    "retirement_date": "leave_date",
}


def _is_empty(value):
    return value is None or value == ""


def move_to_employment_info(apps, schema_editor):
    Employee = apps.get_model("accounts", "Employee")
    EmploymentInfo = apps.get_model("management", "EmploymentInfo")
    AuditLog = apps.get_model("auditlog", "AuditLog")
    database = schema_editor.connection.alias

    for employee in Employee.objects.using(database).order_by("pk").iterator():
        legacy = {name: getattr(employee, name) for name in LEGACY_TO_EMPLOYMENT}
        info = EmploymentInfo.objects.using(database).filter(employee_id=employee.pk).first()

        if info is None:
            if all(_is_empty(value) for value in legacy.values()):
                # 値のない社員（技術管理用アカウントなど）は雇用情報を作らない（従来と同じ扱い）。
                continue
            EmploymentInfo.objects.using(database).create(
                employee_id=employee.pk,
                department=legacy["department"] or "",
                hire_date=legacy["hire_date"],
                leave_date=legacy["retirement_date"],
            )
            continue

        differences = {
            name: value
            for name, value in legacy.items()
            if not _is_empty(value) and value != getattr(info, LEGACY_TO_EMPLOYMENT[name])
        }
        if differences:
            AuditLog.objects.using(database).create(
                actor=None,
                target_employee_id=employee.pk,
                action="employee_update",
                target_model="Employee",
                target_id=str(employee.pk),
                before_data={name: str(value) for name, value in differences.items()},
                after_data={
                    name: (None if getattr(info, LEGACY_TO_EMPLOYMENT[name]) is None
                           else str(getattr(info, LEGACY_TO_EMPLOYMENT[name])))
                    for name in differences
                },
                reason="部署名・入社日の二重保持の解消：使われていなかった社員側の旧値を記録",
                details={"migration": "accounts.0003", "kept": "EmploymentInfo"},
            )


def copy_back_to_employee(apps, schema_editor):
    Employee = apps.get_model("accounts", "Employee")
    EmploymentInfo = apps.get_model("management", "EmploymentInfo")
    database = schema_editor.connection.alias
    for info in EmploymentInfo.objects.using(database).iterator():
        Employee.objects.using(database).filter(pk=info.employee_id).update(
            department=info.department,
            hire_date=info.hire_date,
            retirement_date=info.leave_date,
        )


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_employee_initial_password_expires_at_and_more"),
        ("management", "0007_rename_employment_related_name_and_constraint"),
        ("auditlog", "0004_alter_auditlog_action"),
    ]

    operations = [
        migrations.RunPython(move_to_employment_info, copy_back_to_employee),
        migrations.RemoveField(model_name="employee", name="department"),
        migrations.RemoveField(model_name="employee", name="hire_date"),
        migrations.RemoveField(model_name="employee", name="retirement_date"),
    ]
