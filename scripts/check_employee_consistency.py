"""雇用情報と社員側の保持値を読み取り専用で照合する。"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT))

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings",
)

import django

django.setup()

from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist


def main():
    """部署名・在籍日の保持値を雇用情報と照合する。

    ここでは導入前の確認（12章：入社日未登録 0 件）に必要な件数を数える。
    技術管理用アカウント（is_staff / is_superuser）は対象外。
    """
    Employee = get_user_model()

    total = 0
    missing_info = 0
    missing_hire_date = 0
    missing_department = 0
    mismatched_employment = 0
    unmatched_department = 0

    employees = Employee.objects.filter(is_staff=False, is_superuser=False)
    for employee in employees.select_related("employment_info__department_ref").iterator(chunk_size=200):
        total += 1

        try:
            info = employee.employment_info
        except ObjectDoesNotExist:
            missing_info += 1
            missing_hire_date += 1
            missing_department += 1
            continue

        if info.hire_date is None:
            missing_hire_date += 1
        if not (info.department or "").strip():
            missing_department += 1
        elif info.department_ref_id is None or info.department_ref.name != info.department:
            unmatched_department += 1
        if (employee.retained_department, employee.retained_hire_date, employee.retained_retirement_date) != (
            info.department, info.hire_date, info.leave_date
        ):
            mismatched_employment += 1

    print(f"対象社員={total}")
    print(f"雇用情報なし={missing_info}")
    print(f"入社日未登録={missing_hire_date}")
    print(f"部署未設定={missing_department}")
    print(f"部署マスター未照合={unmatched_department}")
    print(f"社員側の保持値と雇用情報の不一致={mismatched_employment}")

    print("※このスクリプトはDBを書き換えません。")


if __name__ == "__main__":
    main()
