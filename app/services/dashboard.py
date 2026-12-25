"""GET /dashboard: the "Today" page in one request (spec §3.23)."""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutils import local_today
from app.models.habits import Habit
from app.models.planner import MonthPlan
from app.models.user import User
from app.services import achievements, garden, habits, journal, planner, reset, stats, study, valley


def dashboard(db: Session, user: User) -> dict:
    today = local_today()
    garden.lock_finished_months(db, user.id, today)
    achievements.check(db, user)  # bouquets of ended months may complete achievements

    tasks_today = planner.today_tasks(db, user)
    upcoming = study.upcoming_deadlines(db, user, today)

    active = db.scalars(
        select(Habit).where(Habit.user_id == user.id, Habit.is_active).order_by(Habit.id)
    ).all()
    habit_rows = {row["id"]: row for row in habits.list_habits(db, user)}

    plan = db.scalar(
        select(MonthPlan).where(
            MonthPlan.user_id == user.id,
            MonthPlan.year == today.year,
            MonthPlan.month == today.month,
        )
    )
    if plan is not None:
        month = {"id": plan.id, "year": plan.year, "month": plan.month, "title": plan.title,
                 "main_goal": plan.main_goal, "garden": garden.month_garden(db, plan)}  # fmt: skip
    else:
        flower = garden.season_flower(db, today.month)
        month = {
            "id": None, "year": today.year, "month": today.month,
            "title": planner.default_month_title(today.year, today.month), "main_goal": "",
            "garden": {"total": 0, "done": 0, "percent": 0, "stage": "sprout", "is_final": False,
                       "flower": flower.code if flower else None,
                       "sprite": flower.sprite("sprout") if flower else None},
        }  # fmt: skip

    week_start = today - timedelta(days=today.weekday())
    return {
        "date": today,
        "name": user.profile.display_name or user.username,
        "quote": planner.quote_of_the_day(db, today),
        "tasks_today": tasks_today,
        "tasks_done": sum(1 for task in tasks_today if task.is_done),
        "next_deadline": upcoming[0] if upcoming else None,
        "habits_today": [
            {
                "id": h.id,
                "title": h.title,
                "emoji": h.emoji,
                "checked": habit_rows[h.id]["checked_today"],
                "streak": habit_rows[h.id]["streak"],
            }
            for h in active
        ],  # fmt: skip
        "month": month,
        "focus_minutes_today": stats.pomodoro_minutes(db, user, today, today),
        "focus_minutes_week": stats.pomodoro_minutes(db, user, week_start, today),
        "on_this_day": journal.on_this_day(db, user),
        "reset_needed": reset.reset_needed(user),
        "streak": valley.streak_info(db, user),
    }
