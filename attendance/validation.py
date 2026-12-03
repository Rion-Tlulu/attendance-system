"""有効勤務の時間区間と在籍期間の共通チェック（要件定義書 06・07章）。

打刻・修正申請・承認・月次確定で同じ判定を使う。勤務日をまたぐ時間重複
（端点の一致は許可）、在籍期間外の勤務、月次の不整合の検出を担う。
"""

import calendar

from django.db.models import Q

from .models import WorkSession


def employment_dates(employee):
    """在籍期間（入社日・退社日）を返す。正本は雇用情報（management.EmploymentInfo）。

    雇用情報がない社員（技術管理用アカウントなど）は (None, None) ＝期間の制限なし。
    """
    profile = getattr(employee, "employment_info", None)
    if profile is None:
        return None, None
    return profile.hire_date, profile.leave_date


def is_employed_on(employee, work_day, *, dates=None):
    hire_date, leave_date = employment_dates(employee) if dates is None else dates
    # Pre-migration accounts may not yet have a verified hire date. New accounts
    # require one; retain their existing records until an administrator fills it.
    return bool((hire_date is None or hire_date <= work_day) and (leave_date is None or work_day <= leave_date))


def finalized_months_changed_by_dates(employee, old_dates, new_dates):
    """在籍日の変更で、在籍対象かどうかが変わる日を含む確定済みの月（U05）。

    確定版は直接上書きしないため、該当月を先に理由付きで解除してから在籍日を変更する。
    """
    from .models import MonthlyClosing

    months = []
    for target_month in MonthlyClosing.objects.filter(
        employee=employee, status=MonthlyClosing.Status.FINALIZED,
    ).order_by("target_month").values_list("target_month", flat=True):
        last = calendar.monthrange(target_month.year, target_month.month)[1]
        if any(
            is_employed_on(employee, day, dates=old_dates) != is_employed_on(employee, day, dates=new_dates)
            for day in (target_month.replace(day=number) for number in range(1, last + 1))
        ):
            months.append(target_month)
    return months


def employed_during_month(employee, target_month):
    hire_date, leave_date = employment_dates(employee)
    last_day = target_month.replace(day=calendar.monthrange(target_month.year, target_month.month)[1])
    return bool((hire_date is None or hire_date <= last_day)
                and (leave_date is None or leave_date >= target_month))


def overlapping_sessions(employee, start, end, *, exclude_session_id=None):
    """提案された勤務区間（start〜end）と、同じ社員の他の有効勤務との時間重複を返す（06章）。

    - 時間幅のない区間（実働0時間）は重複を作らない。端点だけの一致（退勤07:00と出勤07:00）は許可。
    - 退勤未記録（end が None）の区間は、出勤以後が開いた区間として扱う。
    - 比較するのは変更対象の区間だけ。無関係な旧データ同士の不整合は、この訂正を妨げない。
    """
    if start is None or (end is not None and end <= start):
        return []
    # 重なり得る勤務だけを読む。打刻のたびに過去の全勤務を読み込まない（11章：同時打刻の応答時間）。
    sessions = _effective_sessions(employee).filter(
        Q(clock_out_at__isnull=True) | Q(clock_out_at__gt=start)
    )
    if end is not None:
        sessions = sessions.filter(clock_in_at__lt=end)
    if exclude_session_id is not None:
        sessions = sessions.exclude(pk=exclude_session_id)
    return _conflicting(sessions, start, end)


def _effective_sessions(employee):
    """時間重複の比較対象になる有効勤務（出勤日時があり、記録なしではないもの）。"""
    return WorkSession.objects.filter(
        employee=employee,
        clock_in_at__isnull=False,
    ).exclude(status=WorkSession.Status.NO_RECORD)


def _conflicting(sessions, start, end):
    """sessions のうち、区間 start〜end と時間が重なる勤務を返す（端点だけの一致は重複にしない）。"""
    conflicts = []
    for other in sessions:
        other_start, other_end = other.clock_in_at, other.clock_out_at
        if other_end is not None and other_end <= other_start:
            continue
        if (other_end is None or start < other_end) and (end is None or other_start < end):
            conflicts.append(other)
    return conflicts


def month_integrity_issues(employee, target_month, *, dates=None):
    """対象月の有効勤務の不整合（在籍期間外・時間計算・重複・未完了）を一覧にする（07章 F08）。

    dates を渡した場合（確定版の在籍日）はそれを使い、渡さない場合は現在の在籍日を使う。
    """
    dates = employment_dates(employee) if dates is None else dates
    issues = []
    sessions = WorkSession.objects.filter(
        employee=employee,
        work_date__year=target_month.year,
        work_date__month=target_month.month,
    ).exclude(status=WorkSession.Status.NO_RECORD).prefetch_related("break_intervals")
    # 重複の比較対象（同じ社員の全有効勤務）は1回だけ読み込み、勤務ごとの再取得を避ける。
    # 判定は overlapping_sessions と同じ _conflicting を使う。
    all_effective = list(_effective_sessions(employee))
    for session in sessions:
        if not is_employed_on(employee, session.work_date, dates=dates):
            issues.append((session.work_date, "在籍期間外"))
        start, end = session.clock_in_at, session.clock_out_at
        if start is None or (end is not None and end < start):
            issues.append((session.work_date, "出退勤の日時"))
            continue
        if (end is None or start < end) and _conflicting(
            [other for other in all_effective if other.pk != session.pk], start, end,
        ):
            issues.append((session.work_date, "他の勤務との時間重複"))
        if end is None:
            issues.append((session.work_date, "退勤未記録"))
            continue
        previous_end = start
        for interval in sorted(session.break_intervals.all(), key=lambda item: item.started_at):
            if (interval.started_at < previous_end or interval.ended_at is None
                    or interval.ended_at <= interval.started_at or interval.ended_at > end):
                issues.append((session.work_date, "休憩の日時"))
                break
            previous_end = interval.ended_at
    return issues
