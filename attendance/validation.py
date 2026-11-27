"""Shared checks for the effective working interval and employment dates."""

import calendar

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
    """Compare only the proposed interval with other effective intervals.

    A zero-length interval has no overlap. An open interval extends indefinitely.
    Existing unrelated bad records must not prevent a local correction.
    """
    if start is None or (end is not None and end <= start):
        return []
    sessions = WorkSession.objects.filter(
        employee=employee,
        clock_in_at__isnull=False,
    ).exclude(status=WorkSession.Status.NO_RECORD)
    if exclude_session_id is not None:
        sessions = sessions.exclude(pk=exclude_session_id)
    conflicts = []
    for other in sessions:
        other_start, other_end = other.clock_in_at, other.clock_out_at
        if other_end is not None and other_end <= other_start:
            continue
        if (other_end is None or start < other_end) and (end is None or other_start < end):
            conflicts.append(other)
    return conflicts


def month_integrity_issues(employee, target_month, *, dates=None):
    """Find invalid effective sessions, using the frozen employment dates when supplied."""
    dates = employment_dates(employee) if dates is None else dates
    issues = []
    sessions = WorkSession.objects.filter(
        employee=employee,
        work_date__year=target_month.year,
        work_date__month=target_month.month,
    ).exclude(status=WorkSession.Status.NO_RECORD).prefetch_related("break_intervals")
    for session in sessions:
        if not is_employed_on(employee, session.work_date, dates=dates):
            issues.append((session.work_date, "在籍期間外"))
        start, end = session.clock_in_at, session.clock_out_at
        if start is None or (end is not None and end < start):
            issues.append((session.work_date, "出退勤の日時"))
            continue
        if overlapping_sessions(employee, start, end, exclude_session_id=session.pk):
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
