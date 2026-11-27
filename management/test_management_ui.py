"""管理画面の表示と操作のテスト。

旧 management/tests.py から分割（テスト内容は変更していない）。
"""

# 管理画面の表示と操作
"""新デザインV2の表示・権限テスト。"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from attendance.models import WorkSession
from corrections.models import CorrectionRequest
from corrections.services import current_values


class ManagementUiV2Tests(TestCase):

    def setUp(self):
        Employee = get_user_model()

        self.manager = Employee.objects.create_user(
            employee_number="96001",
            password="UiManagerTest_2026!",
            first_name="管理",
            last_name="担当",
            is_business_admin=True,
        )

        self.employee = Employee.objects.create_user(
            employee_number="96002",
            password="UiEmployeeTest_2026!",
            first_name="一般",
            last_name="社員",
        )

        self.day = date(2026, 9, 15)
        self.jst = ZoneInfo("Asia/Tokyo")

        self.session = WorkSession.objects.create(
            employee=self.employee,
            work_date=self.day,
            clock_in_at=self.dt(9),
            clock_out_at=self.dt(18),
            status=WorkSession.Status.COMPLETED,
        )

        self.client.force_login(self.manager)

    def dt(self, hour, minute=0):
        return datetime(
            2026,
            9,
            15,
            hour,
            minute,
            tzinfo=self.jst,
        )

    def create_correction(self, session=None):
        session = session or self.session

        proposal = current_values(session)

        proposal["clock_out_at"] = self.dt(18, 30).isoformat()

        return CorrectionRequest.objects.create(
            work_session=session,
            requested_by=session.employee,
            original_version=session.version,
            proposal=proposal,
            reason="退勤時刻の修正",
            status=CorrectionRequest.Status.PENDING,
        )

    def test_01_monthly_detail_v2_opens(self):
        """新しい月次詳細画面を表示できる。"""

        response = self.client.get(
            reverse(
                "management:employee_month",
                args=[self.employee.pk, 2026, 9],
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "月次詳細・確定",
        )

        self.assertContains(
            response,
            "v2-kpi-grid",
        )

    def test_02_mobile_records_present(self):
        """スマートフォン用の日別カードがある。"""

        response = self.client.get(
            reverse(
                "management:employee_month",
                args=[self.employee.pk, 2026, 9],
            )
        )

        self.assertContains(
            response,
            "v2-mobile-records",
        )

    def test_month_selector_changes_employee_and_month(self):
        url = reverse("management:employee_month", args=[self.employee.pk, 2026, 9])
        response = self.client.get(url, {"employee": self.manager.pk, "month": "2026-10"})
        self.assertRedirects(response, reverse("management:employee_month", args=[self.manager.pk, 2026, 10]))
        self.assertEqual(self.client.get(url, {"employee": "invalid", "month": "2026-10"}).status_code, 404)

    def test_03_self_month_action_blocked_in_ui(self):
        """自分の月次確定ボタンを表示しない。"""

        response = self.client.get(
            reverse(
                "management:employee_month",
                args=[self.manager.pk, 2026, 9],
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "自分自身の月次勤怠は",
        )

        self.assertNotContains(
            response,
            "この月を確定する",
        )

    def test_04_review_comparison_opens(self):
        """有効値と修正案の比較を表示できる。"""

        correction = self.create_correction()

        response = self.client.get(
            reverse(
                "management:correction_detail",
                args=[correction.pk],
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "現在の有効値",
        )

        self.assertContains(
            response,
            "修正案",
        )

        # 勤務日と同じ日付の時刻は「HH:MM」だけで比較表に表示する。
        self.assertContains(
            response,
            "18:30",
        )

    def test_invalid_review_preserves_reason_and_field_error(self):
        correction = self.create_correction()
        response = self.client.post(reverse("management:correction_review", args=[correction.pk]), {
            "action": "return", "return_reason": "確認" * 251,
        })
        self.assertTemplateUsed(response, "management/correction_review.html")
        self.assertContains(response, "確認" * 251)
        self.assertTrue(response.context["form"].errors)
        correction.refresh_from_db()
        self.assertEqual(correction.status, CorrectionRequest.Status.PENDING)

    def test_05_stale_request_ui_blocked(self):
        """勤務データ版が古い申請を審査できない。"""

        correction = self.create_correction()

        self.session.version += 1
        self.session.save(update_fields=["version"])

        response = self.client.get(
            reverse(
                "management:correction_detail",
                args=[correction.pk],
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "申請後に勤務データが変更されています",
        )

        self.assertNotContains(
            response,
            "この申請を承認する",
        )
