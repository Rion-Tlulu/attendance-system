"""NVDA 確認用のデータを、DB のコピーに作る（verify_settings でのみ実行する）。

    python manage.py shell -c "exec(open('scripts/nvda_check/seed_verification_data.py', encoding='utf-8').read())"

作るもの（パスワードは環境変数 CHECK_PASSWORD。8〜16文字）
- 業務管理者 99901・99902
- 社員 99904「移動 太郎」：前月末から今月1日へ勤務日を移す、審査中の修正申請（月をまたぐ移動）

月の初日は、この申請のため 99904 の打刻が止まる。2日以降に実行する。
"""
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone

from corrections.models import CorrectionRequest

if os.path.basename(str(settings.DATABASES["default"]["NAME"])) == "db.sqlite3":
    raise SystemExit("実 DB には実行できません。verify_settings で DB のコピーを指定してください。")

JST = ZoneInfo("Asia/Tokyo")
PASSWORD = os.environ.get("CHECK_PASSWORD", "")
if not 8 <= len(PASSWORD) <= 16:
    raise SystemExit("CHECK_PASSWORD に8〜16文字のパスワードを設定してください。")

Employee = get_user_model()
today = timezone.localdate()
this_month = today.replace(day=1)
previous_last = this_month - timedelta(days=1)
previous_month = previous_last.replace(day=1)


def make(number, last, first, admin=False):
    user = Employee.objects.create_user(
        employee_number=number, password=PASSWORD, first_name=first, last_name=last,
        is_business_admin=admin,
    )
    user.must_change_password = False
    user.department = "総務部"
    user.hire_date = previous_month
    user.save()
    return user


make("99901", "検証", "管理A", admin=True)
make("99902", "検証", "管理B", admin=True)
mover = make("99904", "移動", "太郎")

CorrectionRequest.objects.create(
    employee=mover, requested_by=mover, work_date=previous_last,
    proposal={
        "clock_in_at": datetime(this_month.year, this_month.month, 1, 9, tzinfo=JST).isoformat(),
        "clock_out_at": datetime(this_month.year, this_month.month, 1, 18, tzinfo=JST).isoformat(),
        "breaks": [],
    },
    reason="勤務日の訂正（NVDA 確認用）",
)
print(f"作成しました：前月 {previous_month:%Y-%m}、移動 {previous_last} → {this_month}")
