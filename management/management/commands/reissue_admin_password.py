"""業務管理者の初期パスワード再発行（U08 の運用経路）。

業務管理者権限のある社員は A03（管理画面）から再発行できない（15章）。
システム運用担当が、本人確認を済ませたうえで、承認した別の業務管理者の社員番号と理由を指定して実行する。

    python manage.py reissue_admin_password --employee-number 10002 --approver-number 10001 --reason "紛失の申告。対面で社員証を確認"

- 平文は標準出力に1回だけ表示する。DB・操作履歴・ログには残さない（パイプでファイルに保存しないこと）。
- 旧パスワードと既存のセッションは無効になり、72時間以内の初回変更が必要になる。
- 停止中の社員には再発行しない（U08）。再有効化後に実行する。
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from auditlog.models import AuditLog
from management.initial_passwords import set_initial_password


class Command(BaseCommand):
    help = "業務管理者の初期パスワードを再発行します（本人確認と別の業務管理者の承認が必要）。"

    def add_arguments(self, parser):
        parser.add_argument("--employee-number", required=True, help="再発行する業務管理者の社員番号")
        parser.add_argument("--approver-number", required=True, help="承認した別の業務管理者の社員番号")
        parser.add_argument("--reason", required=True, help="再発行の理由と本人確認の方法（500文字以内）")

    def handle(self, *args, **options):
        reason = options["reason"].strip()
        if not reason or len(reason) > 500:
            raise CommandError("理由を500文字以内で入力してください。")
        if options["employee_number"] == options["approver_number"]:
            raise CommandError("承認者は再発行の対象者以外の業務管理者にしてください。")

        Employee = get_user_model()
        with transaction.atomic():
            target = Employee.objects.select_for_update().filter(
                employee_number=options["employee_number"],
            ).first()
            approver = Employee.objects.filter(employee_number=options["approver_number"]).first()

            if target is None or not target.is_business_admin or target.is_staff or target.is_superuser:
                raise CommandError("対象は業務管理者の社員に限ります。一般社員は A03 で再発行してください。")
            if not target.is_active:
                raise CommandError("停止中の社員には再発行できません。再有効化してから実行してください。")
            if approver is None or not (approver.is_active and approver.is_business_admin):
                raise CommandError("承認者は利用中の業務管理者を指定してください。")

            password = set_initial_password(target)
            target.save(update_fields=[
                "password", "must_change_password",
                "initial_password_issued_at", "initial_password_expires_at",
            ])
            # 平文・ハッシュは記録しない。
            AuditLog.objects.create(
                actor=approver,
                target_employee=target,
                action=AuditLog.Action.EMPLOYEE_UPDATE,
                target_model="Employee",
                target_id=str(target.pk),
                before_data={"credential_reset": False},
                after_data={"credential_reset": True},
                reason=f"業務管理者の初期パスワード再発行（運用担当が実行）：{reason}",
                details={"route": "reissue_admin_password"},
            )

        expires = timezone.localtime(target.initial_password_expires_at)
        self.stdout.write(f"社員番号: {target.employee_number}")
        self.stdout.write(f"初期パスワード: {password}")
        self.stdout.write(f"有効期限: {expires:%Y-%m-%d %H:%M}（72時間以内に本人が変更）")
        self.stdout.write("本人に個別に渡してください。この表示は再表示できません。")
