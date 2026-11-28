"""社員数・勤務数が増えても SQL の回数が増えないことのテスト（性能の回帰防止。要件定義書 11章）。

登録100人規模で、月次詳細（A04）と月次の整合性チェック（確定・CSV 出力でも使う）が
社員ごと・勤務ごとに SQL を発行していた（N+1）。件数を変えて SQL の回数が同じことを確認する。
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from attendance.models import WorkSession
from attendance.validation import month_integrity_issues

JST = ZoneInfo("Asia/Tokyo")
PASSWORD = "TestPassword_2026!"


def add_sessions(employee, first_day, count):
    for offset in range(count):
        day = first_day + timedelta(days=offset)
        WorkSession.objects.create(
            employee=employee, work_date=day,
            clock_in_at=datetime(day.year, day.month, day.day, 9, tzinfo=JST),
            clock_out_at=datetime(day.year, day.month, day.day, 18, tzinfo=JST),
            status=WorkSession.Status.COMPLETED,
        )


class QueryCountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Employee = get_user_model()
        cls.manager = Employee.objects.create_user(
            employee_number="90001", password=PASSWORD, is_business_admin=True, hire_date=date(2020, 1, 1),
        )
        cls.employee = Employee.objects.create_user(
            employee_number="90002", password=PASSWORD, hire_date=date(2020, 1, 1), department="総務部",
        )

    def count_queries(self, func):
        with CaptureQueriesContext(connection) as context:
            func()
        return len(context.captured_queries)

    def test_month_integrity_check_does_not_query_per_session(self):
        add_sessions(self.employee, date(2026, 10, 1), 3)
        few = self.count_queries(lambda: month_integrity_issues(self.employee, date(2026, 10, 1)))
        add_sessions(self.employee, date(2026, 10, 4), 10)

        many = self.count_queries(lambda: month_integrity_issues(self.employee, date(2026, 10, 1)))

        self.assertEqual(few, many)

    def test_monthly_detail_does_not_query_per_employee_or_session(self):
        Employee = get_user_model()
        url = reverse("management:employee_month", args=[self.employee.pk, 2026, 10])
        self.client.force_login(self.manager)
        add_sessions(self.employee, date(2026, 10, 1), 3)
        self.client.get(url)
        few = self.count_queries(lambda: self.client.get(url))
        for number in range(10):
            Employee.objects.create_user(
                employee_number=f"9100{number}", password=PASSWORD, department="営業部", hire_date=date(2020, 1, 1),
            )
        add_sessions(self.employee, date(2026, 10, 4), 10)

        many = self.count_queries(lambda: self.client.get(url))

        self.assertEqual(few, many)
