
from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
)


class EmployeeAuthenticationForm(AuthenticationForm):
    """社員番号によるログインフォーム。"""

    # 11章：アカウントの有無や停止状態は表示せず、共通の文言で案内する（画面設計 C01）。
    LOGIN_ERROR_MESSAGE = "社員番号またはパスワードを確認してください。"
    error_messages = {
        "invalid_login": LOGIN_ERROR_MESSAGE,
        "inactive": LOGIN_ERROR_MESSAGE,
    }

    username = forms.CharField(
        label="社員番号",
        max_length=20,
        widget=forms.TextInput(
            attrs={
                "autocomplete": "username",
                "inputmode": "text",
                "aria-describedby": "username-help",
                "autofocus": True,
            }
        ),
    )

    password = forms.CharField(
        label="パスワード",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "current-password",
            }
        ),
    )

    # 11章：C01 のパスワード欄の下に置く。初期オフ。チェックしても自動ログインや
    # アプリ独自の保存は行わず、認証成功時にブラウザへ保存を依頼するだけに使う。
    remember_login = forms.BooleanField(
        label="ログイン情報を保存する",
        required=False,
        initial=False,
        widget=forms.CheckboxInput(
            attrs={
                "aria-describedby": "remember-login-help",
                "data-remember-login": "",
            }
        ),
    )


class EmployeePasswordChangeForm(PasswordChangeForm):
    """本人によるパスワード変更フォーム。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["old_password"].label = (
            "現在のパスワード"
        )
        self.fields["new_password1"].label = (
            "新しいパスワード"
        )
        self.fields["new_password2"].label = (
            "新しいパスワード（確認）"
        )

        self.fields["old_password"].widget.attrs.update({
            "autocomplete": "current-password",
        })

        self.fields["new_password1"].widget.attrs.update({
            "autocomplete": "new-password",
            # 15章：入力前に 8〜16 文字の範囲を示す（password_fields.html の説明と関連付け）。
            "aria-describedby": "id_new_password1-range id_new_password1_helptext",
        })

        self.fields["new_password2"].widget.attrs.update({
            "autocomplete": "new-password",
        })
