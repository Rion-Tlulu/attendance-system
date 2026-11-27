from urllib.parse import urlsplit, urlencode, parse_qsl, urlunsplit

from django.core import signing
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import (
    require_GET,
    require_POST,
)

from config.db_errors import SAVE_FAILURE_ERRORS, UNCONFIRMED_SAVE_MESSAGE, log_save_failure

from .models import Notification
from .services import visible_notifications


def safe_notification_path(value):
    """アプリ内の相対パスだけを許可する"""

    if not isinstance(value, str):
        return reverse("notifications:list")

    if not value.startswith("/") or value.startswith("//") or "\\" in value:
        return reverse("notifications:list")

    # ブラウザーはタブや改行を除去して解釈するため（例："/\t/evil.example" → "//evil.example"）、
    # 制御文字・空白を含むパスは外部への遷移に化ける恐れがあるとして拒否する。
    if any(ord(char) <= 0x20 or ord(char) == 0x7F for char in value):
        return reverse("notifications:list")

    parts = urlsplit(value)

    if parts.scheme or parts.netloc:
        return reverse("notifications:list")

    return value


@never_cache
@login_required
@require_GET
def notification_list(request):
    """本人に届いた通知を一覧表示する"""

    notifications = visible_notifications(request.user)

    status = request.GET.get("status", "all")

    if status == "unread":
        notifications = notifications.filter(
            read_at__isnull=True,
        )

    else:
        status = "all"

    unread_count = visible_notifications(request.user).filter(
        read_at__isnull=True,
    ).count()

    page_obj = Paginator(notifications, 20).get_page(request.GET.get("page"))

    return render(
        request,
        "notifications/list.html",
        {
            "page_obj": page_obj,
            "status_filter": status,
            "unread_count": unread_count,
        },
    )


@never_cache
@login_required
@require_POST
def notification_open(request, pk):
    """対象画面へ移動し、正常表示後にその通知だけ既読にする。"""

    notification = get_object_or_404(
        visible_notifications(request.user),
        pk=pk,
        recipient=request.user,
    )

    target = safe_notification_path(notification.target_path)
    parts = urlsplit(target)
    token = signing.dumps(
        {"notification_id": notification.pk, "recipient_id": request.user.pk},
        salt="attendance-notification-open-v1",
    )
    query = parse_qsl(parts.query, keep_blank_values=True)
    query.append(("_notification", token))
    return HttpResponseRedirect(urlunsplit(("", "", parts.path, urlencode(query), parts.fragment)))


@never_cache
@login_required
@require_POST
def mark_read(request, pk):
    """本人が現在閲覧できる通知1件だけを既読にする（14章 個別既読）。"""

    wants_json = "application/json" in request.headers.get("Accept", "")
    notification = get_object_or_404(
        visible_notifications(request.user),
        pk=pk,
        recipient=request.user,
    )
    try:
        # 既読済みの日時は更新しない。
        Notification.objects.filter(pk=notification.pk, read_at__isnull=True).update(read_at=timezone.now())
    except SAVE_FAILURE_ERRORS:
        log_save_failure("notification_mark_read", employee_id=request.user.pk)
        if wants_json:
            return JsonResponse({"ok": False, "error": UNCONFIRMED_SAVE_MESSAGE}, status=503)
        messages.error(request, UNCONFIRMED_SAVE_MESSAGE)

    if wants_json:
        return JsonResponse({"ok": True})
    url = reverse("notifications:list")
    if request.POST.get("status") == "unread":
        url += "?status=unread"
    return HttpResponseRedirect(url)


@never_cache
@login_required
@require_POST
def mark_all_read(request):
    """本人の未読通知だけを既読にする"""

    # 通知パネルからの操作はパネルを開いたまま結果を返す（14章）。
    wants_json = "application/json" in request.headers.get("Accept", "")
    started_at = timezone.now()
    try:
        visible_notifications(request.user).filter(
            read_at__isnull=True,
            created_at__lte=started_at,
        ).update(read_at=started_at)
    except SAVE_FAILURE_ERRORS:
        log_save_failure("notification_mark_all_read", employee_id=request.user.pk)
        if wants_json:
            return JsonResponse({"ok": False, "error": UNCONFIRMED_SAVE_MESSAGE}, status=503)
        messages.error(request, UNCONFIRMED_SAVE_MESSAGE)

    if wants_json:
        return JsonResponse({"ok": True})
    return HttpResponseRedirect(reverse("notifications:list"))


@never_cache
@login_required
@require_GET
def notification_panel(request):
    """右パネルの最新20件と未読件数を返す。"""
    notifications = visible_notifications(request.user)
    count = notifications.filter(read_at__isnull=True).count()
    if request.GET.get("status") == "unread":
        notifications = notifications.filter(read_at__isnull=True)
    items = list(notifications[:20])
    return JsonResponse({
        "unread_count": count,
        "items": [{
            "id": item.pk,
            "title": item.title,
            "body": item.body,
            "created_at": timezone.localtime(item.created_at).strftime("%Y/%m/%d %H:%M"),
            "read": item.is_read,
            "resolved": item.workflow_key == "done",
            "kind_label": item.kind_label,
            "kind_tag": item.kind_tag,
            "kind_icon": item.kind_icon,
            "workflow_key": item.workflow_key,
            "workflow_label": item.workflow_label,
            "open_url": reverse("notifications:open", args=[item.pk]),
            "read_url": reverse("notifications:read", args=[item.pk]),
            "target_label": item.target_label,
        } for item in items],
    })
