"""ログイン情報の保存・自動入力に関わるサーバー側のテスト（要件定義書 11・15章、U07）。

保存と自動入力そのものはブラウザーのパスワードマネージャーが行うため、ここでは
アプリ側の前提（認証の結果の返し方、入力欄の autocomplete、案内文）を確認する。
チェック状態の記録など JavaScript の動作は scripts/browser_check.py で確認する。
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.lockout import lockout_messages

PASSWORD = "Remember-Pass-26"
LOCKOUT_LIMIT = 5


class LoginLockoutResponseTests(TestCase):
    """一時制限（ロック）中も、事前確認（login.js）に日本語の案内を返す（U07）。"""

    @classmethod
    def setUpTestData(cls):
        get_user_model().objects.create_user(employee_number="93001", password=PASSWORD)

    def lock_account(self):
        for _ in range(LOCKOUT_LIMIT):
            self.client.post(reverse("accounts:login"), {"username": "93001", "password": "Wrong-Pass-00"})

    def test_preflight_while_locked_returns_lockout_message_as_json(self):
        self.lock_account()

        response = self.client.post(
            reverse("accounts:login"), {"username": "93001", "password": PASSWORD, "remember_login": "on"},
            HTTP_X_LOGIN_MODE="preflight", HTTP_ACCEPT="application/json",
        )

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json(), {"ok": False, "locked": True, "errors": lockout_messages()})
        # 社員番号を返さず、保存の依頼（store_credential）も返さない。キャッシュさせない。
        self.assertNotIn("93001", response.content.decode())
        self.assertIn("no-store", response["Cache-Control"])
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_regular_submit_while_locked_shows_same_messages_on_page(self):
        self.lock_account()

        response = self.client.post(reverse("accounts:login"), {"username": "93001", "password": PASSWORD})

        self.assertEqual(response.status_code, 429)
        for message in lockout_messages():
            self.assertContains(response, message, status_code=429)
        self.assertNotContains(response, "93001", status_code=429)
        self.assertIn("no-store", response["Cache-Control"])

    @override_settings(AXES_COOLOFF_TIME=timedelta(minutes=30))
    def test_lockout_message_uses_configured_cooloff_minutes(self):
        self.assertIn("30分ほど待ってから", lockout_messages()[0])


class LoginPageGuidanceTests(TestCase):
    def test_remember_option_explains_shared_devices_and_browser_settings(self):
        response = self.client.get(reverse("accounts:login"))

        self.assertContains(response, "共用のパソコンや端末では、ログイン情報を保存しないでください。")
        self.assertContains(response, "ブラウザの設定によって異なります")
        # チェックボックスはラベルの中にあり、説明文と関連付けられている。
        self.assertContains(response, 'aria-describedby="remember-login-help"')
        self.assertContains(response, 'id="remember-login-help"')

    def test_inactive_employee_gets_common_error_without_credential_request(self):
        get_user_model().objects.create_user(employee_number="93002", password=PASSWORD, is_active=False)

        response = self.client.post(
            reverse("accounts:login"), {"username": "93002", "password": PASSWORD, "remember_login": "on"},
            HTTP_X_LOGIN_MODE="preflight", HTTP_ACCEPT="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["errors"], ["社員番号またはパスワードを確認してください。"])
        self.assertNotIn("store_credential", response.json())


class PasswordChangeFormForPasswordManagerTests(TestCase):
    """パスワード変更後に、ブラウザーが保存済みのパスワードを更新できる形にする（15章）。"""

    def setUp(self):
        self.employee = get_user_model().objects.create_user(employee_number="93101", password=PASSWORD)
        self.client.force_login(self.employee)

    def assert_form_identifies_account(self, response):
        html = response.content.decode()
        start = html.index('autocomplete="username"')
        tag = html[html.rindex("<input", 0, start):html.index(">", start) + 1]
        # 社員番号を値に持つ非表示の欄。name がないので送信されない。
        self.assertIn('value="93101"', tag)
        self.assertIn("hidden", tag)
        self.assertNotIn("name=", tag)
        self.assertIn('autocomplete="current-password"', html)
        self.assertEqual(html.count('autocomplete="new-password"'), 2)

    def test_account_page_and_password_change_page_identify_the_account(self):
        for url in (reverse("accounts:overview"), reverse("accounts:password_change")):
            with self.subTest(url=url):
                self.assert_form_identifies_account(self.client.get(url))

    def test_initial_password_change_page_identifies_the_account(self):
        self.employee.must_change_password = True
        self.employee.initial_password_issued_at = timezone.now()
        self.employee.initial_password_expires_at = timezone.now() + timedelta(hours=72)
        self.employee.save()

        self.assert_form_identifies_account(self.client.get(reverse("accounts:password_change")))

    def test_successful_change_lets_the_new_password_log_in(self):
        response = self.client.post(reverse("accounts:password_change"), {
            "old_password": PASSWORD, "new_password1": "Changed-Pass-27", "new_password2": "Changed-Pass-27",
        })

        self.assertRedirects(response, reverse("attendance:home"), fetch_redirect_response=False)
        self.client.post(reverse("accounts:logout"))
        login = self.client.post(reverse("accounts:login"), {"username": "93101", "password": "Changed-Pass-27"})
        self.assertRedirects(login, reverse("attendance:home"), fetch_redirect_response=False)

    def test_failed_change_keeps_the_old_password(self):
        response = self.client.post(reverse("accounts:password_change"), {
            "old_password": "Wrong-Pass-00", "new_password1": "Changed-Pass-27", "new_password2": "Changed-Pass-27",
        })

        self.assertEqual(response.status_code, 200)
        # 入力したパスワードを画面に再表示しない。
        self.assertNotContains(response, "Changed-Pass-27")
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.check_password(PASSWORD))
