"""月次確定時に保存する確定版の値（要件定義書 08章）。

確定中の E02・E03・A04 の表示と CSV は、ここで作った同じ確定版を参照する。
社員情報（番号・氏名・部署・在籍日）も確定時点の値を保存し、後の変更を反映しない。
"""

from .models import WorkSession
from .validation import employment_dates, is_employed_on


def build_closing_snapshot(employee, target_month, report, closing):
    hire_date, leave_date = employment_dates(employee)
    department = employee.department  # 雇用情報（EmploymentInfo）の部署名
    sessions = {
        item.work_date: item for item in WorkSession.objects.filter(
            employee=employee,
            work_date__year=target_month.year,
            work_date__month=target_month.month,
        )
    }
    daily = []
    for row in sorted(report.rows, key=lambda item: item.day):
        if not is_employed_on(employee, row.day):
            continue
        session = sessions.get(row.day)
        daily.append({
            "day": row.day.isoformat(),
            "clock_in_at": session.clock_in_at.isoformat() if session and session.clock_in_at else None,
            "clock_out_at": session.clock_out_at.isoformat() if session and session.clock_out_at else None,
            "break_seconds": row.break_seconds,
            "work_seconds": row.work_seconds,
            "record_state": row.record_label,
            "session_version": session.version if session else None,
        })
    return {
        "employee_number": employee.employee_number,
        # 画面（A01・A04・E02）と同じ「姓 名」の順で保存する。
        "name": employee.display_name,
        "department": department or "",
        "target_month": target_month.strftime("%Y-%m"),
        "hire_date": hire_date.isoformat() if hire_date else None,
        "leave_date": leave_date.isoformat() if leave_date else None,
        "daily": daily,
        "recorded_days": sum(row["work_seconds"] is not None for row in daily),
        "work_seconds": sum(row["work_seconds"] or 0 for row in daily),
        "break_seconds": sum(row["break_seconds"] or 0 for row in daily),
        "incomplete_count": 0,
        "finalized_at": closing.finalized_at.isoformat(),
        "data_version": closing.version,
    }
