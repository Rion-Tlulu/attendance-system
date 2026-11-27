"""docs/decisions.md の U05（在籍日の遡及訂正）と U08（業務管理者の再発行）。"""

from datetime import date
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from attendance.models import MonthlyClosing
from auditlog.models import AuditLog
from management.models import EmploymentInfo


class U05FinalizedMonthEmploymentDateTests(TestCase):
    """在籍対象の日が変わる確定済みの月があれば、在籍日の変更を拒否して解除を案内する。"""

    def setUp(self):
        Employee = get_user_model()
        self.manager = Employee.objects.create_user(
            employee_number="97001", password="U05Manager_2026", is_business_admin=True,
        )
        self.employee = Employee.objects.create_user(
            employee_number="97002", password="U05Employee_2026", last_name="遡及", first_name="太郎",
        )
        self.employee.department = "総務部"
        self.employee.hire_date = date(2025, 4, 1)
        self.employee.save()
        MonthlyClosing.objects.create(
            employee=self.employee, target_month=date(2025, 4, 1),
            status=MonthlyClosing.Status.FINALIZED,
            finalized_by=self.manager, finalized_at=timezone.now(), snapshot={},
        )
        self.client.force_login(self.manager)
        self.url = reverse("management:employment_edit", args=[self.employee.pk])

    def post(self, hire_date, leave_date=""):
        return self.client.post(self.url, {
            "hire_date": hire_date, "leave_date": leave_date, "change_reason": "入社日の訂正",
        })

    def test_change_inside_finalized_month_is_rejected_with_month_named(self):
        response = self.post("2025-04-15")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "2025年4月")
        self.assertContains(response, "確定を解除してから変更")
        self.assertEqual(EmploymentInfo.objects.get(employee=self.employee).hire_date, date(2025, 4, 1))
        self.assertFalse(AuditLog.objects.filter(target_model="EmploymentInfo").exists())

    def test_change_that_leaves_finalized_month_unchanged_is_allowed(self):
        # 退社日を2025年6月末に設定しても、確定済みの4月の在籍対象日は変わらない。
        response = self.post("2025-04-01", "2025-06-30")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(EmploymentInfo.objects.get(employee=self.employee).leave_date, date(2025, 6, 30))

    def test_change_is_allowed_after_reopening(self):
        MonthlyClosing.objects.filter(employee=self.employee).update(status=MonthlyClosing.Status.OPEN)
        response = self.post("2025-04-15")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(EmploymentInfo.objects.get(employee=self.employee).hire_date, date(2025, 4, 15))


class U08ReissueAdminPasswordCommandTests(TestCase):
    def setUp(self):
        Employee = get_user_model()
        self.approver = Employee.objects.create_user(
            employee_number="97101", password="U08Approver_2026", is_business_admin=True,
        )
        self.target = Employee.objects.create_user(
            employee_number="97102", password="U08Target_2026xx", is_business_admin=True,
        )
        self.staff = Employee.objects.create_user(employee_number="97103", password="U08Staff_2026xx")

    def run_command(self, **options):
        out = StringIO()
        call_command("reissue_admin_password", stdout=out, **options)
        return out.getvalue()

    def test_reissues_with_audit_and_invalidates_old_password(self):
        output = self.run_command(
            employee_number="97102", approver_number="97101", reason="紛失の申告。対面で社員証を確認",
        )
        password = next(line.split(": ", 1)[1] for line in output.splitlines() if line.startswith("初期パスワード"))
        self.assertEqual(len(password), 16)
        self.target.refresh_from_db()
        self.assertTrue(self.target.must_change_password)
        self.assertTrue(self.target.check_password(password))
        self.assertFalse(self.target.check_password("U08Target_2026xx"))
        log = AuditLog.objects.get(target_employee=self.target)
        self.assertEqual(log.actor, self.approver)
        self.assertIn("紛失の申告", log.reason)
        self.assertNotIn(password, str(log.before_data) + str(log.after_data) + log.reason + str(log.details))

    def test_rejections(self):
        # 有効な業務管理者を2人以上に保つため、停止前に3人目を置く。
        get_user_model().objects.create_user(
            employee_number="97104", password="U08Third_2026xx", is_business_admin=True,
        )
        self.target.is_active = False
        self.target.save()
        cases = [
            ({"employee_number": "97102", "approver_number": "97101", "reason": "理由"}, "停止中"),
            ({"employee_number": "97103", "approver_number": "97101", "reason": "理由"}, "業務管理者の社員に限ります"),
            ({"employee_number": "97101", "approver_number": "97101", "reason": "理由"}, "対象者以外"),
            ({"employee_number": "97101", "approver_number": "97103", "reason": "理由"}, "承認者"),
            ({"employee_number": "97101", "approver_number": "97102", "reason": " "}, "理由"),
        ]
        for options, message in cases:
            with self.subTest(options=options):
                with self.assertRaisesMessage(CommandError, message):
                    self.run_command(**options)
        self.assertFalse(AuditLog.objects.exists())
