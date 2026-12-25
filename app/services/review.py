"""Weekly Review: the week's statistics next to the reflection form (spec §3.15)."""

from datetime import date, timedelta

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.timeutils import local_today
from app.models.diary import WeeklyReflection
from app.models.goals import Goal, GoalStatus
from app.models.habits import Habit, HabitCheck
from app.models.journal import JournalEntry
from app.models.planner import Task
from app.models.user import User
from app.services import goals, habits, stats

# filled by later stages (achievements earned in the week)
ACHIEVEMENTS_OF_WEEK: list = []


def weekly_review(db: Session, user: User, week_start: date | None = None) -> dict:
    today = local_today()
    start = week_start or today
    start = start - timedelta(days=start.weekday())
    end = start + timedelta(days=6)

    tasks_done, tasks_total = db.execute(
        select(func.count(case((Task.is_done, 1))), func.count())
        .where(Task.user_id == user.id, Task.date.between(start, end))
    ).one()  # fmt: skip

    user_habits = db.scalars(select(Habit).where(Habit.user_id == user.id).order_by(Habit.id)).all()
    ids = [h.id for h in user_habits]
    checks = dict(
        db.execute(
            select(HabitCheck.habit_id, func.count())
            .where(HabitCheck.habit_id.in_(ids), HabitCheck.date.between(start, end))
            .group_by(HabitCheck.habit_id)
        ).all()
    ) if ids else {}  # fmt: skip
    streaks = habits.streaks(db, ids, min(end, today))

    active_goals = db.scalars(
        select(Goal)
        .where(Goal.user_id == user.id, Goal.status == GoalStatus.active)
        .order_by(Goal.id)
    ).all()
    memories = db.scalars(
        select(JournalEntry)
        .where(JournalEntry.user_id == user.id, JournalEntry.date.between(start, end))
        .order_by(JournalEntry.date)
    ).all()
    reflection = db.scalar(
        select(WeeklyReflection).where(
            WeeklyReflection.user_id == user.id, WeeklyReflection.week_start == start
        )
    )
    achievements = [row for fn in ACHIEVEMENTS_OF_WEEK for row in fn(db, user, start, end)]
    return {
        "week_start": start, "week_end": end, "tasks_done": tasks_done, "tasks_total": tasks_total,
        "habits": [
            {"id": h.id, "title": h.title, "emoji": h.emoji, "checks": checks.get(h.id, 0),
             "streak": streaks[h.id]}
            for h in user_habits if h.is_active or checks.get(h.id)
        ],
        "goals": goals.goal_reads(db, list(active_goals)),
        "memories": memories,
        "achievements": achievements,
        "pomodoro_minutes": stats.pomodoro_minutes(db, user, start, end),
        "focus_minutes": stats.focus_minutes(db, user, start, end),
        "reflection": reflection,
    }  # fmt: skip
