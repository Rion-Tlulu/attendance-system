"""未完了記録の発生 ID の管理（要件定義書 14章「未完了の発生 ID と解消・再発」）。

有効値が変わるたびに、退勤未記録・休憩未終了の種別ごとに発生状態を同じトランザクションで更新する。
新しく未完了になったら新しい発生 ID、継続中は同じ ID、解消したら終了とする。
N03 通知（notify_incomplete コマンド）はこの発生 ID 単位で重複を防ぐ。
"""

from django.utils import timezone

from .models import BreakInterval, IncompleteOccurrence, WorkSession


def sync_incomplete_occurrences(session, *, now=None):
    now = now or timezone.now()
    active = session.status != WorkSession.Status.NO_RECORD and session.clock_in_at is not None
    desired = set()
    if active and session.clock_out_at is None:
        desired.add(IncompleteOccurrence.Kind.CLOCK_OUT)
    if active and BreakInterval.objects.filter(
        work_session=session, ended_at__isnull=True,
    ).exists():
        desired.add(IncompleteOccurrence.Kind.BREAK_END)
    open_occurrences = {
        item.kind: item for item in IncompleteOccurrence.objects.select_for_update().filter(
            work_session=session, ended_at__isnull=True,
        )
    }
    for kind, occurrence in open_occurrences.items():
        if kind not in desired:
            occurrence.ended_at = now
            occurrence.save(update_fields=["ended_at"])
    for kind in desired - set(open_occurrences):
        IncompleteOccurrence.objects.create(
            work_session=session, kind=kind, started_at=now,
        )
