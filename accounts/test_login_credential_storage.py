"""「ログイン情報を保存する」（要件定義書 11・15章、U07）。

社員番号とパスワードはアプリで保存する（accounts/saved_login.py）。
ブラウザーでの入力・ログインの操作は scripts/browser_check.py で確認する。
"""

from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import OperationalError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts import saved_login
from accounts.lockout import lockout_messages
from accounts.models import SavedLogin

PASSWORD = "Remember-Pass-26"
LOCKOUT_LIMIT = 5
COOKIE = saved_login.COOKIE_NAME


class LoginLockoutResponseTests(TestCase):
    """一時制限（ロック）中も、login.js に日本語の案内を返す（U07）。"""

    @classmethod
    def setUpTestData(cls):
        get_user_model().objects.create_user(employee_number="93001", password=PASSWORD)

    def lock_account(self):
        for _ in range(LOCKOUT_LIMIT):
            self.client.post(reverse("accounts:login"), {"username": "93001", "password": "Wrong-Pass-00"})

    def test_script_login_while_locked_returns_lockout_message_as_json(self):
        self.lock_account()

        response = self.client.post(
            reverse("accounts:login"), {"username": "93001", "password": PASSWORD, "remember_login": "on"},
            HTTP_X_LOGIN_MODE="fetch", HTTP_ACCEPT="application/json",
        )

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json(), {"ok": False, "locked": True, "errors": lockout_messages()})
        # 社員番号を返さず、ログイン情報も保存しない。キャッシュさせない。
        self.assertNotIn("93001", response.content.decode())
        self.assertIn("no-store", response["Cache-Control"])
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertFalse(SavedLogin.objects.exists())
        self.assertNotIn(COOKIE, response.cookies)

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
    def test_remember_option_explains_shared_devices_and_storage(self):
        response = self.client.get(reverse("accounts:login"))

        self.assertContains(response, "共用のパソコンや端末では、ログイン情報を保存しないでください。")
        self.assertContains(response, "次回から30日間")
        self.assertContains(response, "保存できるのは1件")
        # チェックボックスはラベルの中にあり、説明文と関連付けられている。
        self.assertContains(response, 'aria-describedby="remember-login-help"')
        self.assertContains(response, 'id="remember-login-help"')

    def test_inactive_employee_gets_common_error_without_saving(self):
        get_user_model().objects.create_user(employee_number="93002", password=PASSWORD, is_active=False)

        response = self.client.post(
            reverse("accounts:login"), {"username": "93002", "password": PASSWORD, "remember_login": "on"},
            HTTP_X_LOGIN_MODE="fetch", HTTP_ACCEPT="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["errors"], ["社員番号またはパスワードを確認してください。"])
        self.assertFalse(SavedLogin.objects.exists())


@override_settings(AXES_ENABLED=False)
class SavedLoginTests(TestCase):
    """アプリで保存するログイン情報。ブラウザーごとに1件、有効期限は30日。"""

    def setUp(self):
        Employee = get_user_model()
        self.employee = Employee.objects.create_user(employee_number="93201", password=PASSWORD)
        self.other = Employee.objects.create_user(employee_number="93202", password="Other-Pass-26")

    def login(self, client=None, number="93201", password=PASSWORD, remember=True, script=True):
        client = client or self.client
        data = {"username": number, "password": password}
        if remember:
            data["remember_login"] = "on"
        headers = {"HTTP_X_LOGIN_MODE": "fetch"} if script else {}
        return client.post(reverse("accounts:login"), data, **headers)

    def logout(self, client=None):
        (client or self.client).post(reverse("accounts:logout"))

    def page(self, client=None):
        return (client or self.client).get(reverse("accounts:login"))

    def assert_filled(self, response, number, password):
        form = response.context["form"]
        self.assertEqual(form["username"].value(), number)
        self.assertIn(f'value="{number}"', str(form["username"]))
        self.assertIn(f'value="{password}"', str(form["password"]))
        self.assertIn("checked", str(form["remember_login"]))

    def assert_empty(self, response):
        form = response.context["form"]
        self.assertNotIn("value=", str(form["username"]))
        self.assertNotIn("value=", str(form["password"]))
        self.assertNotIn("checked", str(form["remember_login"]))
        self.assertNotContains(response, PASSWORD)

    def test_filled_after_logout_without_automatic_login(self):
        for script in (True, False):
            with self.subTest(script=script):
                self.login(script=script)
                self.logout()

                response = self.page()

                self.assert_filled(response, "93201", PASSWORD)
                self.assertNotIn("_auth_user_id", self.client.session)
                self.assertIn("no-store", response["Cache-Control"])

    def test_password_is_not_stored_in_plain_text(self):
        response = self.login()

        record = SavedLogin.objects.get()
        token = response.cookies[COOKIE].value
        self.assertEqual(record.employee_number, "93201")
        self.assertNotIn(PASSWORD, record.password_encrypted)
        self.assertNotEqual(record.token_hash, token)
        self.assertNotIn(PASSWORD, token)

    def test_cookie_attributes(self):
        cookie = self.login().cookies[COOKIE]

        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Strict")
        self.assertEqual(cookie["path"], reverse("accounts:login"))
        self.assertEqual(cookie["max-age"], 30 * 24 * 60 * 60)

    def test_another_employee_overwrites_the_saved_one(self):
        self.login()
        self.logout()
        self.login(number="93202", password="Other-Pass-26")
        self.logout()

        self.assertEqual(list(SavedLogin.objects.values_list("employee_number", flat=True)), ["93202"])
        self.assert_filled(self.page(), "93202", "Other-Pass-26")

    def test_each_browser_keeps_its_own_record(self):
        second = Client()
        self.login()
        self.login(client=second, number="93202", password="Other-Pass-26")
        self.logout()
        self.logout(second)

        self.assertEqual(SavedLogin.objects.count(), 2)
        self.assert_filled(self.page(), "93201", PASSWORD)
        self.assert_filled(self.page(second), "93202", "Other-Pass-26")
        # 保存していないブラウザーには表示しない。
        self.assert_empty(self.page(Client()))

    def test_unchecked_login_deletes_the_record(self):
        self.login()
        self.logout()

        self.login(remember=False)
        self.logout()

        self.assertFalse(SavedLogin.objects.exists())
        self.assert_empty(self.page())

    def test_failed_login_keeps_the_record_and_does_not_replace_input(self):
        self.login()
        self.logout()

        response = self.login(number="93202", password="Wrong-Pass-00", script=False)

        self.assertEqual(response.context["form"]["username"].value(), "93202")
        self.assertNotContains(response, PASSWORD)
        self.assertNotContains(response, "Wrong-Pass-00")
        self.assertEqual(SavedLogin.objects.get().employee_number, "93201")

    def test_initial_password_is_not_saved(self):
        self.employee.must_change_password = True
        self.employee.initial_password_issued_at = timezone.now()
        self.employee.initial_password_expires_at = timezone.now() + timedelta(hours=72)
        self.employee.save()

        response = self.login()

        self.assertTrue(response.json()["ok"])
        self.assertFalse(SavedLogin.objects.exists())
        self.assertNotIn(COOKIE, response.cookies)

    def test_business_admin_can_save(self):
        self.employee.is_business_admin = True
        self.employee.save()

        self.login()
        self.logout()

        self.assert_filled(self.page(), "93201", PASSWORD)

    def assert_discarded(self):
        response = self.page()
        self.assert_empty(response)
        self.assertEqual(response.cookies[COOKIE].value, "")
        self.assertFalse(SavedLogin.objects.exists())

    def test_expired_record_is_not_used(self):
        self.login()
        self.logout()
        SavedLogin.objects.update(expires_at=timezone.now() - timedelta(seconds=1))

        self.assert_discarded()

    def test_login_with_the_record_extends_the_expiry(self):
        self.login()
        self.logout()
        SavedLogin.objects.update(expires_at=timezone.now() + timedelta(days=1))

        self.login()

        self.assertGreater(SavedLogin.objects.get().expires_at, timezone.now() + timedelta(days=29))

    def test_password_change_deletes_records_of_all_browsers(self):
        second = Client()
        self.login()
        self.login(client=second)

        self.client.post(reverse("accounts:password_change"), {
            "old_password": PASSWORD, "new_password1": "Changed-Pass-27", "new_password2": "Changed-Pass-27",
        })

        self.assertFalse(SavedLogin.objects.exists())

    def test_deactivation_deletes_the_record(self):
        self.login()
        self.employee.refresh_from_db()
        self.employee.is_active = False
        self.employee.save(update_fields=["is_active"])

        self.assertFalse(SavedLogin.objects.exists())

    def test_changes_without_signals_are_detected_when_reading(self):
        """queryset.update() はシグナルを通らないため、読み出すときに確認する。"""
        from django.contrib.auth.hashers import make_password

        changes = {
            "password": make_password("Changed-Pass-27"),
            "is_active": False,
            "must_change_password": True,
            "employee_number": "93299",
        }
        for name, value in changes.items():
            with self.subTest(changed=name):
                employee = get_user_model().objects.create_user(
                    employee_number=f"933{len(name):02d}", password=PASSWORD,
                )
                client = Client()
                self.login(client=client, number=employee.employee_number)
                self.logout(client)
                get_user_model().objects.filter(pk=employee.pk).update(**{name: value})

                self.assert_empty(self.page(client))
                self.assertFalse(SavedLogin.objects.filter(employee=employee).exists())

    def test_other_updates_keep_the_record(self):
        self.login()
        self.logout()
        self.employee.refresh_from_db()
        self.employee.last_name = "変更"
        self.employee.save()

        self.assert_filled(self.page(), "93201", PASSWORD)

    def test_unknown_cookie_is_removed(self):
        self.client.cookies[COOKIE] = "unknown-token"

        response = self.page()

        self.assert_empty(response)
        self.assertEqual(response.cookies[COOKIE].value, "")

    def test_cannot_be_decrypted_with_another_secret_key(self):
        self.login()
        self.logout()

        with override_settings(SECRET_KEY="another-secret-key-for-test", SECRET_KEY_FALLBACKS=[]):
            self.assert_empty(self.page())

    def test_readable_after_secret_key_rotation_with_fallback(self):
        from django.conf import settings

        self.login()
        self.logout()

        with override_settings(
            SECRET_KEY="another-secret-key-for-test", SECRET_KEY_FALLBACKS=[settings.SECRET_KEY],
        ):
            self.assert_filled(self.page(), "93201", PASSWORD)

    def test_login_continues_when_saving_fails(self):
        with mock.patch.object(SavedLogin.objects, "create", side_effect=OperationalError("locked")):
            with self.assertLogs("attendance.db", level="ERROR") as logs:
                response = self.login()

        self.assertTrue(response.json()["ok"])
        self.assertIn("_auth_user_id", self.client.session)
        self.assertNotIn(COOKIE, response.cookies)
        self.assertNotIn(PASSWORD, "\n".join(logs.output))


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
