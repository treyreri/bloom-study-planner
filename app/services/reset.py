"""Gentle Reset: a calm return after a break (spec §3.22).

A break = no visit for longer than RESET_AFTER_DAYS. While a break is detected,
`touch_last_active` leaves `last_active_at` as it is, so the offer survives the first page
load; finishing or skipping the wizard (`POST /reset/dismiss`) sets it to now.
Nothing here touches bouquets, decorations or achievements (no penalties).
"""

from datetime import date, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.timeutils import local_today, utc_now
from app.models.habits import Habit
from app.models.planner import Task
from app.models.user import User
from app.schemas.review import ResetTasks
from app.services import events, garden, planner


def is_break(last_active_at: datetime | None, now: datetime | None = None) -> bool:
    if last_active_at is None:
        return False
    return (now or utc_now()) - last_active_at > timedelta(days=settings.RESET_AFTER_DAYS)


def reset_needed(user: User) -> bool:
    return user.profile is not None and is_break(user.profile.last_active_at)


def overdue_tasks(db: Session, user: User, today: date) -> list[Task]:
    return list(
        db.scalars(
            select(Task)
            .where(Task.user_id == user.id, Task.is_done.is_(False), Task.date < today)
            .options(selectinload(Task.subject))
            .order_by(Task.date, Task.id)
        )
    )


def reset_state(db: Session, user: User) -> dict:
    today = local_today()
    garden.lock_finished_months(db, user.id, today)
    last = user.profile.last_active_at if user.profile else None
    user_habits = db.scalars(select(Habit).where(Habit.user_id == user.id).order_by(Habit.id))
    return {
        "needed": reset_needed(user),
        "last_active_at": last,
        "days_away": (utc_now() - last).days if last else 0,
        "overdue_tasks": overdue_tasks(db, user, today),
        "habits": list(user_habits),
    }


def act_on_tasks(db: Session, user: User, data: ResetTasks) -> dict:
    """Move (to today or a date), keep or delete overdue tasks; other users' ids → 404."""
    today = local_today()
    garden.lock_finished_months(db, user.id, today)  # bouquets of ended months stay as they are
    ids = set(data.task_ids)
    tasks = db.scalars(select(Task).where(Task.id.in_(ids), Task.user_id == user.id)).all()
    if len(tasks) != len(ids):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Не найдено.")
    if data.action == "move":
        day = data.date or today
        if day < today:
            raise HTTPException(status.HTTP_400_BAD_REQUEST,
                                detail="Перенести можно на сегодня или позже.")  # fmt: skip
        plan = planner.get_or_create_month_plan(db, user, day)
        for task in tasks:
            task.date = day
            task.month_plan_id = plan.id
    elif data.action == "delete":
        db.execute(delete(Task).where(Task.id.in_(ids)))
    db.commit()
    return {"action": data.action, "count": len(tasks)}


def dismiss(db: Session, user: User) -> None:
    """Finish or skip the wizard; after a real break this counts as a return (achievement)."""
    came_back = reset_needed(user)
    if user.profile is not None:
        user.profile.last_active_at = utc_now()
        db.commit()
    if came_back:
        events.emit(db, user, "comeback")
