"""申請詳細（E03 の申請履歴）の URL のテスト。

正式な URL は /employee/corrections/<pk>/。旧 URL（/employee/corrections/<pk>/pk）は、
保存済みの通知の移動先として残っているため、同じ画面を表示し、通知の既読処理も働くことを確認する。
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from attendance.models import WorkSession
from corrections.models import CorrectionRequest
from notifications.models import Notification
from notifications.services import create_notification

JST = ZoneInfo("Asia/Tokyo")


class CorrectionDetailUrlTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = get_user_model().objects.create_user(
            employee_number="97101", password="TestPassword_2026!", last_name="社員", first_name="一般",
        )
        work = WorkSession.objects.create(
            employee=cls.employee, work_date=date(2026, 10, 15),
            clock_in_at=datetime(2026, 10, 15, 9, tzinfo=JST),
            clock_out_at=datetime(2026, 10, 15, 18, tzinfo=JST),
            status=WorkSession.Status.COMPLETED,
        )
        cls.correction = CorrectionRequest.objects.create(
            work_session=work, requested_by=cls.employee, original_version=work.version,
            proposal={}, reason="時刻を修正するため", status=CorrectionRequest.Status.PENDING,
        )

    def setUp(self):
        self.client.force_login(self.employee)

    def test_canonical_url_has_no_trailing_pk_segment(self):
        url = reverse("corrections:detail", args=[self.correction.pk])

        self.assertEqual(url, f"/employee/corrections/{self.correction.pk}/")
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_legacy_url_still_shows_same_screen(self):
        legacy = f"/employee/corrections/{self.correction.pk}/pk"

        self.assertEqual(reverse("corrections:detail_legacy", args=[self.correction.pk]), legacy)
        self.assertEqual(self.client.get(legacy).status_code, 200)

    def test_n02_notification_to_detail_offers_read_after_open(self):
        """N02（申請の処理結果）から申請詳細を開いたとき、既読の送信先が画面に渡る（14章）。

        以前は申請詳細だけ render() で応答しており、通知から開いても既読にならなかった。
        保存済みの旧 URL の通知でも同じく既読にできることを確認する。
        """
        for target_path in (
            reverse("corrections:detail", args=[self.correction.pk]),
            f"/employee/corrections/{self.correction.pk}/pk",
        ):
            with self.subTest(target_path=target_path):
                notification = create_notification(
                    recipient=self.employee, kind=Notification.Kind.CORRECTION_APPROVED,
                    title="修正申請が承認されました", body="確認してください。",
                    target_path=target_path,
                )

                response = self.client.post(
                    reverse("notifications:open", args=[notification.pk]), follow=True,
                )

                self.assertEqual(response.status_code, 200)
                read_url = reverse("notifications:read", args=[notification.pk])
                self.assertContains(response, f'action="{read_url}"')
