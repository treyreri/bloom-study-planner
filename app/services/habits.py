"""Habits: daily checks and the streak (spec §3.5)."""

from datetime import date, timedelta

from fastapi import HTTPException, status
from sqlalchemy import bindparam, delete, select, text
from sqlalchemy.orm import Session

from app.core.timeutils import local_today
from app.models.habits import Habit, HabitCheck
from app.models.user import User
from app.schemas.habits import HabitCreate, HabitUpdate
from app.services import events
from app.services.common import patch_values

# Streak = length of the run of consecutive check dates that ends today or yesterday
# (today can still be checked, so the streak does not break in the morning).
# Consecutive dates share the same value of (date - row_number): the "islands" technique.
STREAKS_SQL = text(
    """
    WITH days AS (
        SELECT habit_id, date,
               date - CAST(ROW_NUMBER() OVER (PARTITION BY habit_id ORDER BY date) AS integer)
                   AS island
        FROM habit_checks
        WHERE habit_id IN :ids AND date <= :today
    ), islands AS (
        SELECT habit_id, COUNT(*) AS length, MAX(date) AS last_day
        FROM days GROUP BY habit_id, island
    )
    SELECT habit_id, length FROM islands WHERE last_day >= :yesterday
    """
).bindparams(bindparam("ids", expanding=True))


def streaks(db: Session, habit_ids: list[int], today: date | None = None) -> dict[int, int]:
    """Current streak for each habit id (0 when there is none), one SQL query."""
    if not habit_ids:
        return {}
    today = today or local_today()
    rows = db.execute(
        STREAKS_SQL, {"ids": habit_ids, "today": today, "yesterday": today - timedelta(days=1)}
    ).all()
    result = dict.fromkeys(habit_ids, 0)
    result.update({habit_id: length for habit_id, length in rows})
    return result


def streak(db: Session, habit_id: int, today: date | None = None) -> int:
    return streaks(db, [habit_id], today)[habit_id]


def month_bounds(year: int, month: int) -> tuple[date, date]:
    start = date(year, month, 1)
    end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return start, end


def list_habits(
    db: Session, user: User, year: int | None = None, month: int | None = None
) -> list[dict]:
    """Habits with streak, today's check and the checks of the month (for the grid)."""
    today = local_today()
    start, end = month_bounds(year or today.year, month or today.month)
    habits = db.scalars(select(Habit).where(Habit.user_id == user.id).order_by(Habit.id)).all()
    ids = [h.id for h in habits]
    checks: dict[int, list[date]] = {habit_id: [] for habit_id in ids}
    if ids:
        rows = db.execute(
            select(HabitCheck.habit_id, HabitCheck.date)
            .where(HabitCheck.habit_id.in_(ids), HabitCheck.date.between(start, end))
            .order_by(HabitCheck.date)
        )
        for habit_id, day in rows:
            checks[habit_id].append(day)
    checked_today = select(HabitCheck.habit_id).where(
        HabitCheck.habit_id.in_(ids), HabitCheck.date == today
    )
    today_checked = set(db.scalars(checked_today)) if ids else set()
    current = streaks(db, ids, today)
    return [
        {
            "id": h.id, "title": h.title, "emoji": h.emoji, "is_active": h.is_active,
            "streak": current[h.id], "checked_today": h.id in today_checked, "checks": checks[h.id],
        }
        for h in habits
    ]  # fmt: skip


def habit_read(db: Session, habit: Habit) -> dict:
    today = local_today()
    checked = db.scalar(
        select(HabitCheck.id).where(HabitCheck.habit_id == habit.id, HabitCheck.date == today)
    )
    return {
        "id": habit.id, "title": habit.title, "emoji": habit.emoji, "is_active": habit.is_active,
        "streak": streak(db, habit.id, today), "checked_today": checked is not None, "checks": [],
    }  # fmt: skip


def create_habit(db: Session, user: User, data: HabitCreate) -> Habit:
    habit = Habit(user_id=user.id, **data.model_dump())
    db.add(habit)
    db.commit()
    db.refresh(habit)
    return habit


def update_habit(db: Session, habit: Habit, data: HabitUpdate) -> Habit:
    for key, value in patch_values(data).items():
        setattr(habit, key, value)
    db.commit()
    db.refresh(habit)
    return habit


def set_check(db: Session, habit: Habit, day: date, checked: bool) -> None:
    """Put or remove the check of one day (no commit)."""
    exists = db.scalar(
        select(HabitCheck.id).where(HabitCheck.habit_id == habit.id, HabitCheck.date == day)
    )
    if checked and exists is None:
        db.add(HabitCheck(habit_id=habit.id, date=day))
    elif not checked and exists is not None:
        db.execute(delete(HabitCheck).where(HabitCheck.id == exists))


def toggle_check(db: Session, habit: Habit, day: date | None = None) -> dict:
    """Check the day; a second call removes the check. Future days cannot be checked."""
    today = local_today()
    day = day or today
    if day > today:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Будущий день отметить нельзя.")
    checked = db.scalar(
        select(HabitCheck.id).where(HabitCheck.habit_id == habit.id, HabitCheck.date == day)
    )
    set_check(db, habit, day, checked is None)
    db.commit()
    if checked is None:
        events.emit(db, habit.user, "habit")
    return {
        "habit_id": habit.id, "date": day, "checked": checked is None,
        "streak": streak(db, habit.id, today),
    }  # fmt: skip
