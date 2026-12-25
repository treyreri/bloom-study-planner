"""
The bell on the "Today" page (ported from the old Django NotificationsView): upcoming and overdue
deadlines, overdue and today's open tasks. Read-only, only the current user's rows.
"""

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.timeutils import local_today
from app.models.planner import Task
from app.models.study import Deadline
from app.models.user import User

# deadlines have no "done" flag: one that passed less than a week ago is still shown as overdue
OVERDUE_DEADLINE_DAYS = 7
UPCOMING_DEADLINE_DAYS = 14
OVERDUE_TASKS_LIMIT = 20


def _deadline(d: Deadline, today: date) -> dict:
    return {
        "id": d.id, "subject_id": d.subject_id, "subject": d.subject, "title": d.title,
        "kind": d.kind, "due_date": d.due_date, "days_left": (d.due_date - today).days,
    }  # fmt: skip


def notifications(db: Session, user: User, today: date | None = None) -> dict:
    today = today or local_today()
    mine = select(Deadline).where(Deadline.user_id == user.id)
    upcoming = db.scalars(
        mine.where(Deadline.due_date >= today,
                   Deadline.due_date <= today + timedelta(days=UPCOMING_DEADLINE_DAYS))
        .order_by(Deadline.due_date, Deadline.id)
    ).all()  # fmt: skip
    overdue = db.scalars(
        mine.where(Deadline.due_date < today,
                   Deadline.due_date >= today - timedelta(days=OVERDUE_DEADLINE_DAYS))
        .order_by(Deadline.due_date.desc(), Deadline.id)
    ).all()  # fmt: skip
    open_tasks = (Task.user_id == user.id) & Task.is_done.is_(False)
    overdue_filter = open_tasks & (Task.date < today)
    overdue_tasks = db.scalars(
        select(Task).where(overdue_filter).order_by(Task.date, Task.created_at, Task.id)
        .limit(OVERDUE_TASKS_LIMIT)
    ).all()  # fmt: skip
    return {
        "date": today,
        "upcoming_deadlines": [_deadline(d, today) for d in upcoming],
        "overdue_deadlines": [_deadline(d, today) for d in overdue],
        "overdue_tasks": overdue_tasks,
        "overdue_tasks_count": db.scalar(select(func.count(Task.id)).where(overdue_filter)) or 0,
        "today_tasks": db.scalars(
            select(Task).where(open_tasks & (Task.date == today))
            .order_by(Task.created_at, Task.id)
        ).all(),
    }  # fmt: skip
