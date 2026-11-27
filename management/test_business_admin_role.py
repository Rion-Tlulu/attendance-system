"""業務管理者権限（A06）の画面と人数制約のテスト。

旧 management/tests.py から分割（テスト内容は変更していない）。
"""

# 管理者権限

"""業務管理者権限の画面と人数制約。"""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse

from auditlog.models import AuditLog
from management.models import Department
from management.templatetags.a03_directory import a03_directory


class BusinessAdminRoleTests(TestCase):
    """業務管理者権限の操作・人数制約に関するテスト。"""

    def setUp(self):
        Employee = get_user_model()

        self.manager = Employee.objects.create_user(
            employee_number="91001",
            password="TestPassword_2026!",
            is_business_admin=True,
        )

        self.employee = Employee.objects.create_user(
            employee_number="91002",
            password="TestPassword_2026!",
        )

        self.other = Employee.objects.create_user(
            employee_number="91003",
            password="TestPassword_2026!",
        )

        self.client.force_login(self.manager)

    def url(self, employee=None):
        return reverse(
            "management:employee_role",
            args=[(employee or self.employee).pk],
        )

    def data(
        self,
        expected="employee",
        desired="admin",
        reason="運用担当の承認済み",
    ):
        return {
            "expected_role": expected,
            "desired_role": desired,
            "change_reason": reason,
        }

    def test_role_list_search_keeps_global_manager_count(self):
        self.other.is_business_admin = True
        self.other.save(update_fields=["is_business_admin"])
        response = self.client.get(reverse("management:role_list"), {"q": self.employee.employee_number, "role": "employee"})
        self.assertEqual([item.pk for item in response.context["employees"]], [self.employee.pk])
        self.assertEqual(response.context["active_manager_count"], 2)
        self.assertContains(response, self.url())
        detail = self.client.get(self.url())
        self.assertContains(detail, '?q=91002&amp;role=employee')

    def test_sole_manager_can_grant_second_manager_with_audit(self):
        # 社員一覧 → 社員詳細 → 業務管理者権限の変更（画面 16・19）
        directory = self.client.get(reverse("management:employees"))
        detail_url = reverse("management:employee_edit", args=[self.employee.pk])
        self.assertContains(directory, detail_url)
        self.assertContains(self.client.get(detail_url), self.url())

        edit = self.client.get(
            reverse(
                "management:employee_edit",
                args=[self.employee.pk],
            )
        )
        self.assertContains(edit, self.url())

        self.assertContains(
            self.client.get(self.url()),
            "業務管理者権限の変更",
        )

        response = self.client.post(
            self.url(),
            self.data(),
        )
        self.assertEqual(response.status_code, 302)

        self.employee.refresh_from_db()
        self.assertTrue(self.employee.is_business_admin)
        self.assertFalse(self.employee.is_staff)
        self.assertFalse(self.employee.is_superuser)

        role_logs = AuditLog.objects.filter(
            action=AuditLog.Action.ROLE_CHANGE,
            target_employee=self.employee,
        )
        self.assertEqual(role_logs.count(), 1)

        log = role_logs.get()
        self.assertEqual(log.actor_id, self.manager.pk)
        self.assertEqual(log.reason, "運用担当の承認済み")
        self.assertEqual(
            log.before_data["is_business_admin"],
            False,
        )
        self.assertEqual(
            log.after_data["is_business_admin"],
            True,
        )

        self.client.force_login(self.employee)
        self.assertRedirects(
            self.client.get(reverse("management:home")),
            reverse("management:attendance_list"),
        )

    def test_cannot_revoke_one_of_only_two_active_managers(self):
        self.client.post(
            self.url(),
            self.data(),
        )

        response = self.client.post(
            self.url(),
            self.data(
                expected="admin",
                desired="employee",
                reason="管理者交代",
            ),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "2人以上")

        self.employee.refresh_from_db()
        self.assertTrue(self.employee.is_business_admin)

        self.assertEqual(
            AuditLog.objects.filter(
                action=AuditLog.Action.ROLE_CHANGE,
                target_employee=self.employee,
            ).count(),
            1,
        )

    def test_third_manager_can_be_revoked_but_not_self(self):
        self.client.post(
            self.url(),
            self.data(),
        )

        self.other.is_business_admin = True
        self.other.save(update_fields=["is_business_admin"])

        response = self.client.post(
            self.url(),
            self.data(
                expected="admin",
                desired="employee",
                reason="交代済み",
            ),
        )

        self.assertEqual(response.status_code, 302)

        self.employee.refresh_from_db()
        self.assertFalse(self.employee.is_business_admin)

        self.assertEqual(
            get_user_model()
            .objects.filter(
                is_active=True,
                is_business_admin=True,
            )
            .count(),
            2,
        )

        self.client.force_login(self.employee)
        self.assertEqual(
            self.client.get(reverse("management:home")).status_code,
            403,
        )

        self.client.force_login(self.manager)

        own = self.client.post(
            self.url(self.manager),
            self.data(
                expected="admin",
                desired="employee",
                reason="自分を取消",
            ),
        )

        self.assertContains(
            own,
            "自分自身の業務管理者権限",
        )

        self.manager.refresh_from_db()
        self.assertTrue(self.manager.is_business_admin)

    def test_inactive_and_technical_accounts_cannot_be_granted(self):
        self.employee.is_active = False
        self.employee.save(update_fields=["is_active"])

        self.assertContains(
            self.client.post(
                self.url(),
                self.data(),
            ),
            "利用停止中",
        )

        self.employee.refresh_from_db()
        self.assertFalse(self.employee.is_business_admin)

        self.other.is_staff = True
        self.other.save(update_fields=["is_staff"])

        self.assertContains(
            self.client.post(
                self.url(self.other),
                self.data(),
            ),
            "技術管理用",
        )

        self.other.refresh_from_db()
        self.assertFalse(self.other.is_business_admin)

    def test_stale_form_and_missing_reason_are_rejected(self):
        self.assertContains(
            self.client.post(
                self.url(),
                self.data(reason=""),
            ),
            "変更理由",
        )

        self.employee.is_business_admin = True
        self.employee.save(update_fields=["is_business_admin"])

        response = self.client.post(
            self.url(),
            self.data(),
        )

        self.assertContains(
            response,
            "再読み込み",
        )

    def test_ordinary_employee_is_forbidden_and_csrf_is_required(self):
        self.client.force_login(self.other)

        self.assertEqual(
            self.client.get(self.url()).status_code,
            403,
        )

        self.assertEqual(
            self.client.post(
                self.url(),
                self.data(),
            ).status_code,
            403,
        )

        client = Client(enforce_csrf_checks=True)
        client.force_login(self.manager)

        self.assertEqual(
            client.post(
                self.url(),
                self.data(),
            ).status_code,
            403,
        )

    def test_audit_failure_rolls_back_role_grant(self):
        with patch(
            "accounts.signals.AuditLog.objects.create",
            side_effect=RuntimeError("audit failed"),
        ):
            with self.assertRaises(RuntimeError):
                self.client.post(
                    self.url(),
                    self.data(),
                )

        self.employee.refresh_from_db()
        self.assertFalse(self.employee.is_business_admin)

    def test_directory_manager_count_excludes_inactive_accounts(self):
        self.other.is_business_admin = True
        self.other.is_active = False

        self.other.save(
            update_fields=[
                "is_business_admin",
                "is_active",
            ]
        )

        request = RequestFactory().get(reverse("management:employees"))
        request.user = self.manager

        self.assertEqual(
            a03_directory({"request": request})["manager_count"],
            1,
        )

    def test_employee_edit_still_works_and_cannot_disable_second_manager(self):
        """社員編集と管理者2人以上の保護を検証する。"""

        # Phase 2対応：
        # テスト用DBに部署マスターを作成する。
        department = Department.objects.create(
            name="総務",
            code=1,
            is_active=True,
        )

        edit_url = reverse(
            "management:employee_edit",
            args=[self.employee.pk],
        )
        edit_state = self.client.get(edit_url).context["edit_state"]

        # 1. 一般社員の情報更新
        updated = self.client.post(
            edit_url,
            {
                "employee_number": self.employee.employee_number,
                "first_name": "更新",
                "last_name": "社員",
                "department_choice": str(department.pk),
                "is_active": "on",
                "change_reason": "社員情報の更新",
                "edit_state": edit_state,
            },
        )

        # 失敗時にフォームエラーを確認できるようにする。
        if updated.status_code != 302:
            form = updated.context.get("form") if updated.context else None
            errors = (
                form.errors.as_json()
                if form is not None
                else "フォームエラーを取得できませんでした。"
            )
            self.fail(
                "社員情報の更新に失敗しました。"
                f" HTTPステータス: {updated.status_code}"
                f" フォームエラー: {errors}"
            )

        self.assertEqual(updated.status_code, 302)

        self.employee.refresh_from_db()
        self.assertEqual(self.employee.first_name, "更新")
        self.assertEqual(self.employee.department, "総務")

        # 2. 2人目の管理者に昇格
        role_response = self.client.post(
            self.url(),
            self.data(),
        )

        self.assertEqual(role_response.status_code, 302)

        self.employee.refresh_from_db()
        self.assertTrue(self.employee.is_business_admin)

        # 3. 管理者が2人しかいない状態で
        #    2人目を利用停止にしようとする。
        disabled = self.client.post(
            edit_url,
            {
                "employee_number": self.employee.employee_number,
                "first_name": "更新",
                "last_name": "社員",
                "department_choice": str(department.pk),
                "change_reason": "管理者交代前の停止試行",
                "edit_state": self.client.get(edit_url).context["edit_state"],
            },
        )

        # 管理者2人以上の制約により停止できない。
        self.assertContains(
            disabled,
            "2人以上",
        )

        self.employee.refresh_from_db()
        self.assertTrue(self.employee.is_active)
