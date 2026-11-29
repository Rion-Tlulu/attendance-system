from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth import get_user_model, login as auth_login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import (
    LoginView,
    LogoutView,
    PasswordChangeView,
)
from django.db import transaction
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from config.db_errors import SAVE_FAILURE_ERRORS, UNCONFIRMED_SAVE_MESSAGE, log_save_failure

from .forms import (
    EmployeeAuthenticationForm,
    EmployeePasswordChangeForm,
)


@method_decorator(never_cache, name="dispatch")
class EmployeeLoginView(LoginView):
    """社員用ログイン画面。期限切れ初期パスワードではログインさせない。"""

    template_name = "accounts/login.html"
    authentication_form = EmployeeAuthenticationForm

    # login.js が送る「事前確認」のヘッダー（11章：ログイン情報の保存）。
    # 事前確認では認証だけを確認し、結果に応じて次のどちらかを返す。
    # - 保存を依頼する場合（チェックあり・認証成功・変更後のパスワード）：
    #   ここではログインせず store_credential=True を返す。login.js はフォームを
    #   通常送信してログインし、ブラウザ標準の「パスワードを保存」確認を出させる。
    # - それ以外：ここでログインし、移動先を返す（フォームを通常送信しないため、
    #   アプリからブラウザへ保存を依頼しない）。
    CREDENTIAL_STORE_HEADER = "X-Login-Mode"
    CREDENTIAL_STORE_VALUE = "preflight"

    @classmethod
    def is_preflight(cls, request):
        """login.js からの事前確認か（ロック時の応答 accounts/lockout.py でも使う）。"""
        return request.headers.get(cls.CREDENTIAL_STORE_HEADER) == cls.CREDENTIAL_STORE_VALUE

    def _credential_store_mode(self):
        return self.is_preflight(self.request)

    def form_invalid(self, form):
        if self._credential_store_mode():
            # 認証失敗時は共通の案内だけを返す（アカウントの有無・停止状態は返さない）。
            errors = [str(error) for error in form.non_field_errors()]
            for name in ("username", "password"):
                errors.extend(
                    f"{form.fields[name].label}：{error}" for error in form.errors.get(name, [])
                )
            return JsonResponse(
                {"ok": False, "errors": errors or [form.LOGIN_ERROR_MESSAGE]},
                status=400,
            )
        return super().form_invalid(form)

    def form_valid(self, form):
        user = form.get_user()
        expires_at = getattr(user, "initial_password_expires_at", None)
        if (
            user.must_change_password
            and expires_at is not None
            and timezone.now() >= expires_at
        ):
            form.add_error(
                None,
                "初期パスワードの有効期限が切れています。"
                "管理担当者へ再発行を依頼してください。",
            )
            return self.form_invalid(form)
        if self._credential_store_mode():
            # 11章：チェックありで、変更後のパスワード（初期パスワードではない）で
            # 認証に成功した場合だけ、ブラウザへの保存依頼を許可する。
            store_credential = bool(
                form.cleaned_data.get("remember_login")
                and not user.must_change_password
            )
            if store_credential:
                # ログインはフォームの通常送信で行う（ブラウザが保存確認を出す条件）。
                return JsonResponse({"ok": True, "store_credential": True})
            auth_login(self.request, user)
            return JsonResponse({
                "ok": True,
                "redirect": self.get_success_url(),
                "store_credential": False,
            })
        return super().form_valid(form)

    def get_success_url(self):
        user = self.request.user
        if user.is_authenticated and user.must_change_password:
            return reverse("accounts:password_change")
        return super().get_success_url()


@method_decorator(never_cache, name="dispatch")
class EmployeePasswordChangeView(PasswordChangeView):
    """本人によるパスワード変更。変更必須・期限を同時に解除する。"""

    template_name = "accounts/password_change.html"
    form_class = EmployeePasswordChangeForm
    success_url = reverse_lazy("attendance:home")

    def form_valid(self, form):
        try:
            return self._save_password(form)
        except SAVE_FAILURE_ERRORS:
            # ロールバック済み。旧パスワードのままの可能性があるため成功と表示しない。
            log_save_failure("password_change", employee_id=self.request.user.pk)
            form.add_error(None, UNCONFIRMED_SAVE_MESSAGE)
            return self.form_invalid(form)

    def _save_password(self, form):
        with transaction.atomic():
            current = get_user_model().objects.select_for_update().get(pk=self.request.user.pk)
            expires_at = current.initial_password_expires_at
            if (current.must_change_password and expires_at is not None
                    and timezone.now() >= expires_at):
                logout(self.request)
                messages.error(self.request, "初期パスワードの期限が切れています。再発行を依頼してください。")
                return HttpResponseRedirect(reverse("accounts:login"))
            if current.password != self.request.user.password:
                logout(self.request)
                messages.error(self.request, "認証情報が更新されました。もう一度ログインしてください。")
                return HttpResponseRedirect(reverse("accounts:login"))
            user = form.save()
            user.must_change_password = False
            user.initial_password_issued_at = None
            user.initial_password_expires_at = None
            user.save(update_fields=[
                "must_change_password",
                "initial_password_issued_at",
                "initial_password_expires_at",
            ])

        # パスワード変更後も本人の現在のセッションは維持する。
        update_session_auth_hash(self.request, user)
        messages.success(self.request, "パスワードを変更しました。")
        return HttpResponseRedirect(self.get_success_url())


class EmployeeLogoutView(LogoutView):
    """ログアウト処理。"""

    next_page = reverse_lazy("accounts:login")


def account_context(employee):
    """アカウント画面に表示する本人の情報（社員画面・管理者画面で共通）。"""
    department = getattr(employee, "department", None)
    department_label = str(department) if department else "未設定"
    is_business_admin = bool(
        getattr(employee, "is_business_admin", False)
    )
    account_role = (
        "管理者権限あり" if is_business_admin else "一般社員"
    )
    display_name = getattr(employee, "display_name", "")
    if not display_name:
        display_name = (
            employee.get_full_name() or employee.employee_number
        )

    return {
        "employee_number": employee.employee_number,
        "display_name": display_name,
        "department_label": department_label,
        "account_role": account_role,
        "is_business_admin": is_business_admin,
        "account_active": employee.is_active,
        "password_form": EmployeePasswordChangeForm(user=employee),
    }


@never_cache
@login_required
@require_GET
def account_overview(request):
    """社員画面のアカウント情報と使い方を表示する。"""
    return render(request, "accounts/overview.html", account_context(request.user))


@never_cache
@login_required
@require_GET
def usage_guide(request):
    """勤怠管理システムの使い方を表示する。"""
    return render(request, "accounts/guide.html")
