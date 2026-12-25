"""Aggregations in the database: study timer (§3.7) and Focus Mode (§3.8) minutes."""

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.timeutils import local_today
from app.models.focus import FocusSession, FocusStatus, PomodoroSession
from app.models.planner import Task
from app.models.study import Subject
from app.models.user import User

NO_SUBJECT = "Без предмета"
NO_SUBJECT_COLOR = "#F48FA0"


def local_date(column):
    """The calendar date of a UTC timestamp in TIME_ZONE, computed by PostgreSQL."""
    return func.date(func.timezone(settings.TIME_ZONE, column))


def period_bounds(period: str, today: date) -> tuple[date, date]:
    """Current calendar week (Mon–Sun) or month."""
    if period == "week":
        start = today - timedelta(days=today.weekday())
        return start, start + timedelta(days=6)
    start = today.replace(day=1)
    end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return start, end


def pomodoro_minutes(db: Session, user: User, start: date, end: date) -> int:
    day = local_date(PomodoroSession.started_at)
    total = db.scalar(
        select(func.coalesce(func.sum(PomodoroSession.duration_min), 0)).where(
            PomodoroSession.user_id == user.id, day.between(start, end)
        )
    )
    return int(total)


def pomodoro_stats(db: Session, user: User, period: str, today: date | None = None) -> dict:
    today = today or local_today()
    start, end = period_bounds(period, today)
    day = local_date(PomodoroSession.started_at)
    in_period = (PomodoroSession.user_id == user.id, day.between(start, end))

    total, sessions = db.execute(
        select(func.coalesce(func.sum(PomodoroSession.duration_min), 0), func.count())
        .where(*in_period)
    ).one()  # fmt: skip
    minutes = func.sum(PomodoroSession.duration_min)
    by_subject = db.execute(
        select(PomodoroSession.subject_id, Subject.name, Subject.color, minutes)
        .outerjoin(Subject, Subject.id == PomodoroSession.subject_id)
        .where(*in_period)
        .group_by(PomodoroSession.subject_id, Subject.name, Subject.color)
        .order_by(minutes.desc())
    ).all()
    by_day = db.execute(
        select(day, minutes).where(*in_period).group_by(day).order_by(day)
    ).all()  # fmt: skip
    return {
        "period": period,
        "start": start,
        "end": end,
        "total_minutes": int(total),
        "sessions": sessions,
        "by_subject": [
            {
                "subject_id": sid,
                "name": name or NO_SUBJECT,
                "color": color or NO_SUBJECT_COLOR,
                "minutes": int(m),
            }
            for sid, name, color, m in by_subject
        ],  # fmt: skip
        "by_day": [{"date": d, "minutes": int(m)} for d, m in by_day],
    }


NO_TASK = "Задача удалена"


def focus_minutes(db: Session, user: User, start: date, end: date) -> int:
    day = local_date(FocusSession.ended_at)
    total = db.scalar(
        select(func.coalesce(func.sum(FocusSession.actual_min), 0)).where(
            FocusSession.user_id == user.id, FocusSession.status == FocusStatus.finished,
            day.between(start, end),
        )
    )  # fmt: skip
    return int(total)


def focus_stats(db: Session, user: User, period: str, today: date | None = None) -> dict:
    """Minutes of finished Focus Mode sessions per task (GROUP BY in the database)."""
    today = today or local_today()
    start, end = period_bounds(period, today)
    in_period = (
        FocusSession.user_id == user.id, FocusSession.status == FocusStatus.finished,
        local_date(FocusSession.ended_at).between(start, end),
    )  # fmt: skip
    total, sessions = db.execute(
        select(func.coalesce(func.sum(FocusSession.actual_min), 0), func.count()).where(*in_period)
    ).one()
    minutes = func.sum(FocusSession.actual_min)
    rows = db.execute(
        select(FocusSession.task_id, Task.title, minutes)
        .outerjoin(Task, Task.id == FocusSession.task_id)
        .where(*in_period)
        .group_by(FocusSession.task_id, Task.title)
        .order_by(minutes.desc())
    ).all()
    return {
        "period": period, "start": start, "end": end, "total_minutes": int(total),
        "sessions": sessions,
        "by_task": [{"task_id": tid, "title": title or NO_TASK, "minutes": int(m)}
                    for tid, title, m in rows],
    }  # fmt: skip
