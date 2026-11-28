"""ログイン失敗が続いたときの一時制限（ロック）の応答（要件定義書 11章・U07）。

django-axes がロック中と判断したときに呼ぶ（settings.AXES_LOCKOUT_CALLABLE）。

- 通常のフォーム送信：ロックの案内画面（accounts/lockout.html）を返す。
- ログイン画面の事前確認（login.js の fetch）：同じ案内文を JSON で返す。
  画面を移動せずにエラー欄へ表示するため。案内画面へ移動すると、ブラウザーが
  「ログインに成功した」と判断して、パスワードの保存を提案してしまうおそれがある。

どちらも社員番号やアカウントの有無は返さない。キャッシュさせない。
"""

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.utils.cache import add_never_cache_headers

from .views import EmployeeLoginView

LOCKOUT_STATUS = 429


def lockout_messages():
    """ロック中の案内文（画面と事前確認で共通）。制限時間は設定値から作る。"""

    minutes = max(1, int(settings.AXES_COOLOFF_TIME.total_seconds() // 60))
    return [
        f"ログインの失敗が続いたため、しばらくログインを受け付けません。{minutes}分ほど待ってから、もう一度お試しください。",
        "急ぐ場合や心当たりがない場合は、社内問い合わせ窓口へ連絡してください。",
    ]


def lockout_response(request, original_response=None, credentials=None):
    """django-axes から呼ばれ、ロック中の応答を返す。"""

    if EmployeeLoginView.is_preflight(request):
        response = JsonResponse(
            {"ok": False, "locked": True, "errors": lockout_messages()},
            status=LOCKOUT_STATUS,
        )
    else:
        response = render(
            request, "accounts/lockout.html", {"lockout_messages": lockout_messages()},
            status=LOCKOUT_STATUS,
        )
    add_never_cache_headers(response)
    return response
