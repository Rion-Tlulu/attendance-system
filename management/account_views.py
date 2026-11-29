"""管理者画面の「アカウントと使い方」（社員画面の C02 とは別の画面）。

社員画面は打刻・自分の勤怠の使い方、管理者画面は管理業務の使い方を案内する。
パスワードは社員画面と同じアカウントのものを変更する。処理は社員画面と同じものを使い、
画面の枠と変更後の移動先だけを管理者画面にする。
"""

from django.shortcuts import render
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from accounts.views import EmployeePasswordChangeView, account_context

from .access import business_admin_required


@never_cache
@business_admin_required
@require_GET
def account(request):
    """管理者画面のアカウント情報と、管理業務の使い方の要点を表示する。"""
    return render(request, "management/account.html", account_context(request.user))


@never_cache
@business_admin_required
@require_GET
def guide(request):
    """管理業務の使い方ガイドを表示する。"""
    return render(request, "management/guide.html")


@method_decorator(business_admin_required, name="dispatch")
class ManagementPasswordChangeView(EmployeePasswordChangeView):
    """管理者画面からのパスワード変更。変更後は管理者画面のアカウントへ戻る。"""

    success_url = reverse_lazy("management:account")
    extra_context = {
        "back_url": reverse_lazy("management:account"),
    }
