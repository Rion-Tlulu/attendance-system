"""ログイン失敗の記録に、誤入力したパスワードなどを残さないことのテスト（11章・T10）。

社員番号欄の値は、登録済みの社員番号と一致する場合だけ監査履歴と django-axes の
試行記録に残す。一致しない値は「（未登録の入力）」に置き換える。
"""

from axes.models import AccessAttempt
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.login_identifiers import UNREGISTERED_LOGIN_IDENTIFIER, recorded_login_identifier
from auditlog.models import AuditLog

PASSWORD = "TestPassword_2026!"
# 社員番号欄に誤って入力された想定のパスワード
MISTYPED_SECRET = "Secret-Pass-77"


class LoginFailureRecordTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = get_user_model().objects.create_user(
            employee_number="20001", password=PASSWORD,
        )

    def post_login(self, username, password="wrong-password"):
        return self.client.post(reverse("accounts:login"), {"username": username, "password": password})

    def test_registered_number_is_recorded_as_is(self):
        self.post_login("20001")

        audit = AuditLog.objects.get(action=AuditLog.Action.AUTH_FAILURE)
        self.assertEqual(audit.target_id, "20001")
        self.assertEqual(AccessAttempt.objects.get().username, "20001")

    def test_unregistered_input_is_not_recorded(self):
        self.post_login(MISTYPED_SECRET)

        audit = AuditLog.objects.get(action=AuditLog.Action.AUTH_FAILURE)
        self.assertEqual(audit.target_id, UNREGISTERED_LOGIN_IDENTIFIER)
        self.assertNotIn(MISTYPED_SECRET, str(audit.before_data) + str(audit.after_data) + str(audit.details))
        attempt = AccessAttempt.objects.get()
        self.assertEqual(attempt.username, UNREGISTERED_LOGIN_IDENTIFIER)
        # POST 内容の記録でも社員番号欄の値を伏せる。
        self.assertNotIn(MISTYPED_SECRET, attempt.post_data)

    def test_lockout_still_counts_registered_number(self):
        for _ in range(5):
            self.post_login("20001")

        response = self.post_login("20001", PASSWORD)

        # 5回失敗後は正しいパスワードでもロックされる（U07）。社員番号は表示しない。
        self.assertNotEqual(response.status_code, 302)
        self.assertNotContains(response, "20001", status_code=response.status_code)

    def test_helper_handles_empty_and_long_values(self):
        self.assertEqual(recorded_login_identifier(""), "")
        self.assertEqual(recorded_login_identifier(None), "")
        self.assertEqual(recorded_login_identifier("2" * 50), UNREGISTERED_LOGIN_IDENTIFIER)
