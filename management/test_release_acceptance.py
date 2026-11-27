"""v1.4 リリース修正の受入テスト。

旧 management/tests.py から分割（テスト内容は変更していない）。
"""

# リリース受入条件

"""v1.4 リリース修正の受入テスト。"""

import csv
from datetime import date, datetime
from io import StringIO
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from attendance.models import WorkSession
from auditlog.models import AuditLog
from management.models import (
    Department,
    EmploymentInfo,
    ExportBatch,
)
from management.services import (
    finalize_month,
    reopen_month,
)
from notifications.models import Notification


class ReleaseAcceptanceTests(TestCase):
    """リリース受入テスト。"""

    def setUp(self):
        Employee = get_user_model()

        self.manager = Employee.objects.create_user(
            employee_number="91001",
            password="ManagerPass_2026!",
            is_business_admin=True,
        )

        self.employee = Employee.objects.create_user(
            employee_number="91002",
            password="EmployeePass_2026!",
            first_name="花子",
            last_name="山田",
        )

        self.client.force_login(self.manager)

    def test_registration_and_reset_are_one_time_and_not_cached(self):
        """社員登録と初期パスワード再発行の受入テスト。"""

        # テスト専用DBに部署を登録する。
        department = Department.objects.create(
            name="営業部",
            code=1,
            is_active=True,
        )

        # 社員登録。
        create = self.client.post(
            reverse("management:employee_create"),
            {
                "first_name": "太郎",
                "last_name": "佐藤",
                "department_choice": str(department.pk),
                "hire_date": "2026-04-01",
            },
        )

        self.assertEqual(create.status_code, 200)

        # 社員登録に失敗した場合、
        # 原因を確認できるようにする。
        created_exists = (
            get_user_model().objects.filter(employee_number="10001").exists()
        )

        if not created_exists:
            form = None

            if create.context:
                form = create.context.get("form")

            errors = (
                form.errors.as_json()
                if form is not None
                else "フォームエラーを取得できませんでした。"
            )

            self.fail("社員登録に失敗しました。" f" フォームエラー: {errors}")

        self.assertContains(
            create,
            "初期パスワード",
        )

        self.assertIn(
            "no-store",
            create["Cache-Control"],
        )

        created = get_user_model().objects.get(employee_number="10001")

        # 所属部署の保存確認。
        self.assertEqual(
            created.department,
            "営業部",
        )

        # 初期パスワード再発行の確認画面。
        reset_url = reverse(
            "management:employee_password_reset",
            args=[created.pk],
        )

        confirm = self.client.get(reset_url)

        self.assertEqual(
            confirm.status_code,
            200,
        )

        self.assertContains(
            confirm,
            "再発行の確認",
        )

        ticket = confirm.context["ticket"]

        # 初期パスワードを再発行する。
        reset = self.client.post(
            reset_url,
            {
                "ticket": ticket,
                "confirm": "yes",
            },
        )

        self.assertEqual(
            reset.status_code,
            200,
        )

        self.assertContains(
            reset,
            "初期パスワード再発行が完了",
        )

        self.assertIn(
            "no-store",
            reset["Cache-Control"],
        )

        # 同一チケットの再利用を禁止する。
        replay = self.client.post(
            reset_url,
            {
                "ticket": ticket,
                "confirm": "yes",
            },
        )

        self.assertEqual(
            replay.status_code,
            400,
        )

        self.assertNotIn(
            "初期パスワード再発行が完了",
            replay.content.decode(),
        )

    def test_month_notifications_for_finalize_reopen_refinalize(self):
        """月次確定・再開・再確定の通知テスト。"""

        month = date(2026, 9, 1)

        args = {
            "manager_id": self.manager.pk,
            "employee_id": self.employee.pk,
            "target_month": month,
        }

        finalize_month(
            **args,
            checked_no_record=True,
        )

        reopen_month(
            **args,
            reason="再確認が必要",
        )

        finalize_month(
            **args,
            checked_no_record=True,
        )

        kinds = list(
            Notification.objects.filter(recipient=self.employee)
            .order_by("created_at", "pk")
            .values_list("kind", flat=True)
        )

        self.assertEqual(
            kinds,
            [
                Notification.Kind.MONTH_FINALIZED,
                Notification.Kind.MONTH_REOPENED,
                Notification.Kind.MONTH_FINALIZED,
            ],
        )

    def test_csv_schema_values_and_employment_period(self):
        """CSV出力と在籍期間の受入テスト。"""

        month = date(2026, 9, 1)
        jst = ZoneInfo("Asia/Tokyo")

        WorkSession.objects.create(
            employee=self.employee,
            work_date=date(2026, 9, 15),
            clock_in_at=datetime(
                2026,
                9,
                15,
                9,
                tzinfo=jst,
            ),
            clock_out_at=datetime(
                2026,
                9,
                15,
                18,
                tzinfo=jst,
            ),
            status=WorkSession.Status.COMPLETED,
        )

        EmploymentInfo.objects.create(
            employee=self.employee,
            department="営業部",
            hire_date=date(2026, 9, 15),
            leave_date=date(2026, 9, 20),
        )

        finalize_month(
            manager_id=self.manager.pk,
            employee_id=self.employee.pk,
            target_month=month,
            checked_no_record=True,
        )

        base = {
            "month": "2026-09",
            "scope": "employee",
            "department": "",
            "employee_number": self.employee.employee_number,
            "mode": "download",
        }

        url = reverse("management:bulk_export")
        preview = self.client.post(url, {**base, "mode": "preview"})
        created = self.client.post(url, {
            **base, "confirmation": preview.context["summary"]["confirmation"],
        })

        self.assertEqual(
            created.status_code,
            302,
        )

        batch = ExportBatch.objects.get()

        daily = self.client.post(
            reverse(
                "management:batch_download",
                args=[
                    batch.output_id,
                    "daily",
                ],
            )
        )

        self.assertEqual(
            daily.status_code,
            200,
        )

        self.assertTrue(daily.content.startswith(b"\xef\xbb\xbf"))

        self.assertIn(
            b"\r\n",
            daily.content,
        )

        daily_rows = list(csv.reader(StringIO(daily.content.decode("utf-8-sig"))))

        self.assertEqual(
            daily_rows[0],
            [
                "社員番号",
                "氏名",
                "部署",
                "勤務日",
                "出勤日時",
                "退勤日時",
                "休憩秒数",
                "実働秒数",
                "記録状態",
                "確定状態",
                "データ版",
            ],
        )

        self.assertEqual(
            len(daily_rows),
            7,
        )

        self.assertEqual(
            daily_rows[1][4:6],
            [
                "2026-09-15 09:00:00",
                "2026-09-15 18:00:00",
            ],
        )

        self.assertEqual(
            daily_rows[1][7],
            "32400",
        )

        monthly = self.client.post(
            reverse(
                "management:batch_download",
                args=[
                    batch.output_id,
                    "monthly",
                ],
            )
        )

        self.assertEqual(
            monthly.status_code,
            200,
        )

        monthly_rows = list(csv.reader(StringIO(monthly.content.decode("utf-8-sig"))))

        self.assertEqual(
            monthly_rows[0],
            [
                "社員番号",
                "氏名",
                "部署",
                "対象月",
                "勤務記録日数",
                "実働秒数合計",
                "休憩秒数合計",
                "未完了件数",
                "確定日時",
                "データ版",
            ],
        )

        self.assertEqual(
            monthly_rows[1][4:8],
            [
                "1",
                "32400",
                "0",
                "0",
            ],
        )

        exports = list(
            AuditLog.objects.filter(
                action=AuditLog.Action.CSV_EXPORT,
                target_model="ExportBatch",
                target_id=str(batch.output_id),
            ).order_by("pk")
        )

        self.assertEqual(
            [item.details["format"] for item in exports],
            [
                "daily",
                "monthly",
            ],
        )

        self.assertTrue(
            all(item.details["output_id"] == str(batch.output_id) for item in exports)
        )

    def test_role_change_and_login_failure_are_audited(self):
        """権限変更とログイン失敗の監査テスト。"""

        self.employee.is_business_admin = True

        self.employee.save(
            update_fields=[
                "is_business_admin",
            ]
        )

        self.assertTrue(
            AuditLog.objects.filter(
                action=AuditLog.Action.ROLE_CHANGE,
                target_employee=self.employee,
            ).exists()
        )

        self.client.logout()

        self.client.post(
            reverse("accounts:login"),
            {
                "username": self.employee.employee_number,
                "password": "incorrect-password",
            },
        )

        self.assertTrue(
            AuditLog.objects.filter(action=AuditLog.Action.AUTH_FAILURE).exists()
        )
