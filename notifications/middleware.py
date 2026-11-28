"""通知先の表示が成功した場合だけ、画面へ既読POSTの送信先を渡す。"""

from urllib.parse import parse_qsl, urlsplit

from django.core import signing
from django.urls import reverse
from django.utils.deprecation import MiddlewareMixin
from django.views.decorators.cache import add_never_cache_headers

from .services import visible_notifications


class NotificationDestinationMiddleware(MiddlewareMixin):
    def process_template_response(self, request, response):
        user = getattr(request, "user", None)
        token = request.GET.get("_notification")
        if (response.status_code != 200 or not token or user is None
                or not user.is_authenticated or request.method != "GET"):
            return response
        try:
            payload = signing.loads(
                token,
                salt="attendance-notification-open-v1",
                max_age=600,
            )
        except signing.BadSignature:
            return response
        if payload.get("recipient_id") != user.pk:
            return response
        notification = visible_notifications(user).filter(
            pk=payload.get("notification_id"), read_at__isnull=True,
        ).first()
        if notification is None:
            return response
        target = urlsplit(notification.target_path)
        actual_query = sorted(
            (key, value) for key, value in parse_qsl(request.META.get("QUERY_STRING", ""), keep_blank_values=True)
            if key != "_notification"
        )
        if request.path == target.path and actual_query == sorted(parse_qsl(target.query, keep_blank_values=True)):
            # 画面取得は既読を変更しない。描画後にブラウザーがCSRF付きで更新する。
            response.context_data["notification_open_read_url"] = reverse(
                "notifications:read", args=[notification.pk],
            )
            add_never_cache_headers(response)
        return response
