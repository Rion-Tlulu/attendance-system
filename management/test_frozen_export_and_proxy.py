"""確定版・CSV 出力 ID・代理申請・社員状態画面の回帰テスト（v1.4.3）。

旧 management/tests.py から分割（テスト内容は変更していない）。
"""

# 分割前は前のセクションの import に依存していた名前を明示的に import する。
from management.models import Department, ExportBatch

# v1.4.3 確定版・代理申請の回帰試験

"""Frozen closing and paired CSV export acceptance checks."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.core import signing
from django.test import RequestFactory, TestCase
from django.urls import resolve, reverse

from attendance.models import WorkSession
from attendance.templatetags.f11_charts import f11_manager_chart
from management.export_batches import create_export_batch, current_snapshots, write_snapshot_csv
from management.services import finalize_month, reopen_month
from corrections.models import CorrectionRequest


class FrozenExportTests(TestCase):
    def setUp(self):
        Employee = get_user_model()
        self.employee = Employee.objects.create_user(
            employee_number="0007", password="TestPassword_2026!",
            hire_date=date(2024, 1, 1), first_name="=営業",
        )
        self.manager = Employee.objects.create_user(
            employee_number="9001", password="TestPassword_2026!",
            is_business_admin=True,
        )
        WorkSession.objects.create(
            employee=self.employee, work_date=date(2024, 1, 2),
            clock_in_at=datetime(2024, 1, 2, 9, tzinfo=ZoneInfo("Asia/Tokyo")),
            clock_out_at=datetime(2024, 1, 2, 18, tzinfo=ZoneInfo("Asia/Tokyo")),
            status=WorkSession.Status.COMPLETED,
        )

    def test_reopen_invalidates_both_files_of_output_id(self):
        closing = finalize_month(
            manager_id=self.manager.pk, employee_id=self.employee.pk,
            target_month=date(2024, 1, 1), checked_no_record=True,
        )
        self.assertEqual(closing.snapshot["employee_number"], "0007")
        batch = create_export_batch(self.manager, [self.employee], date(2024, 1, 1))
        daily = write_snapshot_csv(current_snapshots(batch), "daily")
        monthly = write_snapshot_csv(current_snapshots(batch), "monthly")
        self.assertIn("TXT_=営業", daily)
        self.assertIn("0007", monthly)
        self.assertIn("32400", monthly)
        reopen_month(
            manager_id=self.manager.pk, employee_id=self.employee.pk,
            target_month=date(2024, 1, 1), reason="訂正のため",
        )
        batch.refresh_from_db()
        self.assertIsNotNone(batch.invalidated_at)
        self.assertIn("確定が解除", batch.invalidation_reason)
        finalize_month(
            manager_id=self.manager.pk, employee_id=self.employee.pk,
            target_month=date(2024, 1, 1), checked_no_record=True,
        )
        with self.assertRaises(ValueError):
            current_snapshots(batch)
        self.client.force_login(self.manager)
        detail = self.client.get(reverse("management:batch_detail", args=[batch.output_id]))
        self.assertContains(detail, "失効理由")
        self.assertNotContains(detail, "日次明細CSVを取得")
        for output_format in ("daily", "monthly"):
            response = self.client.post(reverse("management:batch_download", args=[batch.output_id, output_format]))
            self.assertContains(response, "確定が解除", status_code=409)

    def test_bulk_export_requires_confirmation_and_rejects_changed_closing(self):
        month = date(2024, 1, 1)
        finalize = {
            "manager_id": self.manager.pk, "employee_id": self.employee.pk,
            "target_month": month, "checked_no_record": True,
        }
        finalize_month(**finalize)
        self.client.force_login(self.manager)
        url = reverse("management:bulk_export")
        data = {"month": "2024-01", "scope": "employee", "employee_number": self.employee.employee_number}
        response = self.client.post(url, {**data, "mode": "create"})
        self.assertContains(response, "再確認", status_code=400)
        self.assertFalse(ExportBatch.objects.exists())

        preview = self.client.post(url, {**data, "mode": "preview"})
        self.assertContains(preview, "0007")
        self.assertContains(preview, "CSVの対象社員")
        old_token = preview.context["summary"]["confirmation"]
        reopen_month(manager_id=self.manager.pk, employee_id=self.employee.pk, target_month=month, reason="訂正")
        finalize_month(**finalize)

        response = self.client.post(url, {**data, "mode": "create", "confirmation": old_token})
        self.assertContains(response, "再確認", status_code=400)
        self.assertFalse(ExportBatch.objects.exists())
        confirmed = self.client.post(url, {
            **data, "mode": "create", "confirmation": response.context["summary"]["confirmation"],
        })
        self.assertEqual(confirmed.status_code, 302)

    def test_single_export_rejects_duplicate_frozen_number_outside_scope(self):
        month = date(2024, 1, 1)
        second = get_user_model().objects.create_user(
            employee_number="0008", password="TestPassword_2026!", hire_date=month,
        )
        finalize_month(
            manager_id=self.manager.pk, employee_id=self.employee.pk,
            target_month=month, checked_no_record=True,
        )
        closing = finalize_month(
            manager_id=self.manager.pk, employee_id=second.pk,
            target_month=month, checked_no_record=True,
        )
        self.client.force_login(self.manager)
        args = [self.employee.pk, 2024, 1]
        detail = self.client.get(reverse("management:employee_month", args=args))
        self.assertTrue(detail.context["csv_confirmation"])
        created = self.client.post(
            reverse("management:month_csv", args=args),
            {"confirmation": detail.context["csv_confirmation"]},
        )
        self.assertEqual(created.status_code, 302)
        batch = ExportBatch.objects.get()

        closing.snapshot["employee_number"] = self.employee.employee_number
        closing.save(update_fields=["snapshot"])
        response = self.client.post(reverse("management:batch_download", args=[batch.output_id, "monthly"]))
        self.assertContains(response, "社員番号が重複", status_code=409)
        batch.refresh_from_db()
        self.assertIn("社員番号が重複", batch.invalidation_reason)

    def test_finalized_manager_chart_uses_frozen_values(self):
        closing = finalize_month(
            manager_id=self.manager.pk, employee_id=self.employee.pk,
            target_month=date(2024, 1, 1), checked_no_record=True,
        )
        self.assertEqual(closing.integrity_check_result["issue_count"], 0)
        url = reverse("management:employee_month", args=[self.employee.pk, 2024, 1])
        request = RequestFactory().get(url)
        request.user = self.manager
        request.resolver_match = resolve(url)
        original = f11_manager_chart({"request": request})
        self.assertEqual(original["rows"][1]["seconds"], 32400)
        WorkSession.objects.filter(employee=self.employee).update(
            clock_out_at=datetime(2024, 1, 2, 20, tzinfo=ZoneInfo("Asia/Tokyo")),
        )
        frozen = f11_manager_chart({"request": request})
        self.assertEqual(frozen["rows"][1]["seconds"], 32400)


class ProxyConfirmationTests(TestCase):
    def setUp(self):
        Employee = get_user_model()
        self.employee = Employee.objects.create_user(
            employee_number="0021", password="TestPassword_2026!",
            hire_date=date(2024, 1, 1), is_active=False,
        )
        self.manager = Employee.objects.create_user(
            employee_number="9021", password="TestPassword_2026!",
            is_business_admin=True,
        )
        self.client.force_login(self.manager)
        self.url = reverse("management:proxy_correction", args=[self.employee.pk, 2024, 1, 2])

    def test_confirmation_return_preserves_input_and_submission(self):
        response = self.client.post(self.url, {
            "clock_in_at": "2024-01-02T09:00:00",
            "clock_out_at": "2024-01-02T18:00:00",
            "reason": "本人から電話で申告", "proxy_reason": "アカウント停止中",
            "evidence_name": "勤務記録表", "evidence_date": "2024-01-03",
            "evidence_method": "原本を照合", "breaks-TOTAL_FORMS": "0",
            "breaks-INITIAL_FORMS": "0", "breaks-MIN_NUM_FORMS": "0",
            "breaks-MAX_NUM_FORMS": "20",
        })
        self.assertEqual(response.status_code, 200)
        token = response.context["confirm_token"]
        self.assertContains(response, "代理申請の確認")
        returned = self.client.post(self.url, {"return_token": token})
        self.assertEqual(returned.status_code, 200)
        self.assertEqual(returned.context["form"].initial["reason"], "本人から電話で申告")
        self.assertEqual(returned.context["evidence_form"].initial["evidence_name"], "勤務記録表")
        self.assertEqual(returned.context["evidence_form"].initial["evidence_date"], "2024-01-03")
        self.assertEqual(returned.context["evidence_form"].initial["evidence_method"], "原本を照合")
        self.assertEqual(CorrectionRequest.objects.count(), 0)
        confirmed = self.client.post(self.url, {"confirm_token": token})
        self.assertEqual(confirmed.status_code, 302)
        correction = CorrectionRequest.objects.get()
        self.assertTrue(correction.is_proxy)
        self.assertIsNone(correction.work_session_id)
        # 資料名・確認日・確認方法は1つの確認情報にまとめて保存する（画面 24）。
        self.assertEqual(correction.evidence, "資料名：勤務記録表／確認日：2024-01-03／確認方法：原本を照合")

    def test_evidence_fields_are_each_required(self):
        response = self.client.post(self.url, {
            "clock_in_at": "2024-01-02T09:00:00",
            "clock_out_at": "2024-01-02T18:00:00",
            "reason": "本人から電話で申告", "proxy_reason": "アカウント停止中",
            "evidence_name": "勤務記録表", "evidence_date": "", "evidence_method": "",
            "breaks-TOTAL_FORMS": "0", "breaks-INITIAL_FORMS": "0",
            "breaks-MIN_NUM_FORMS": "0", "breaks-MAX_NUM_FORMS": "20",
        })
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("confirm_token", response.context)
        self.assertIn("evidence_date", response.context["evidence_form"].errors)
        self.assertIn("evidence_method", response.context["evidence_form"].errors)

    def test_malformed_signed_token_does_not_crash(self):
        token = signing.dumps({"actor_id": self.manager.pk}, salt="attendance-proxy-v1")
        response = self.client.post(self.url, {"return_token": token})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "最初から入力してください")
        self.assertEqual(CorrectionRequest.objects.count(), 0)



class EmployeeStatusPageTests(TestCase):
    """画面 19：社員詳細の「利用を停止」から確認画面を経て停止・再開する。"""

    def setUp(self):
        Employee = get_user_model()
        self.department = Department.objects.create(name="総務", code=1, is_active=True)
        self.manager = Employee.objects.create_user(
            employee_number="9101", password="TestPassword_2026!", is_business_admin=True,
        )
        Employee.objects.create_user(
            employee_number="9102", password="TestPassword_2026!", is_business_admin=True,
        )
        self.employee = Employee.objects.create_user(
            employee_number="1101", password="TestPassword_2026!", department="総務",
            first_name="花子", last_name="山田",
        )
        self.client.force_login(self.manager)
        self.status_url = reverse("management:employee_status", args=[self.employee.pk])

    def _submit(self, page, reason):
        data = {
            "operation_id": page.context["operation_id"],
            "edit_state": page.context["edit_state"],
            "displayed_candidate": "",
            "last_name": self.employee.last_name,
            "first_name": self.employee.first_name,
            "department_choice": str(page.context["department_id"]),
            "change_reason": reason,
        }
        if not page.context["employee"].is_active:
            data["is_active"] = "on"
        return self.client.post(reverse("management:employee_edit", args=[self.employee.pk]), data)

    def test_detail_links_to_status_page_and_stop_requires_reason(self):
        detail = self.client.get(reverse("management:employee_edit", args=[self.employee.pk]))
        self.assertContains(detail, self.status_url)
        self.assertContains(detail, "利用を停止")

        page = self.client.get(self.status_url)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "停止の理由")

        missing = self._submit(page, "")
        self.assertEqual(missing.status_code, 200)
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.is_active)

        page = self.client.get(self.status_url)
        stopped = self._submit(page, "退職のため")
        self.assertEqual(stopped.status_code, 302)
        self.employee.refresh_from_db()
        self.assertFalse(self.employee.is_active)

        page = self.client.get(self.status_url)
        self.assertContains(page, "利用を再開する")
        resumed = self._submit(page, "復職のため")
        self.assertEqual(resumed.status_code, 302)
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.is_active)

    def test_self_stop_is_not_offered_and_employee_cannot_open(self):
        own = self.client.get(reverse("management:employee_status", args=[self.manager.pk]))
        self.assertContains(own, "自分自身を利用停止にはできません。")
        self.assertNotContains(own, 'name="change_reason"')
        self.client.force_login(self.employee)
        self.assertEqual(self.client.get(self.status_url).status_code, 403)
