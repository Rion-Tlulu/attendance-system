"""ログイン失敗の記録に残す「社員番号欄の値」を決める。

社員番号欄にパスワードを誤って入力すると、その値が監査履歴（A05）や
django-axes の試行記録にそのまま残ってしまう。そこで、入力値が登録済みの
社員番号と完全に一致する場合だけ記録し、それ以外は共通の文字列に置き換える。

- 監査履歴：accounts/signals.py の audit_login_failure が使う。
- 失敗回数の制限：settings.AXES_USERNAME_CALLABLE から axes_username が呼ばれる。
  未登録の入力は同じ文字列にまとまるため、同じ IP からの未登録入力は合計で回数を数える。

画面には社員番号の有無を表示しない（11章）。ここで決めた値は管理者だけが見る記録に使う。
"""

from django.contrib.auth import get_user_model

# 未登録の入力（誤入力したパスワードの可能性がある値）の代わりに記録する文字列。
UNREGISTERED_LOGIN_IDENTIFIER = "（未登録の入力）"


def recorded_login_identifier(value):
    """記録してよい社員番号を返す。登録済みの番号でなければ共通の文字列にする。"""

    text = str(value or "")
    if not text:
        return ""
    # 社員番号は最大20文字。それより長い値は登録済みの番号ではない。
    if len(text) <= 20 and get_user_model().objects.filter(employee_number=text).exists():
        return text
    return UNREGISTERED_LOGIN_IDENTIFIER


def axes_username(request, credentials):
    """django-axes が試行記録と回数制限に使う利用者名（AXES_USERNAME_CALLABLE）。"""

    if credentials:
        value = credentials.get("username") or credentials.get("employee_number")
    else:
        value = getattr(request, "POST", {}).get("username")
    return recorded_login_identifier(value)
