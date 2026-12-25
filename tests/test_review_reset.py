"""Weekly Review (§3.15) and Gentle Reset (§3.22), spec §7 test 13."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select

from app.core.timeutils import local_today
from app.models.diary import WeeklyReflection
from app.models.focus import FocusSession, FocusStatus, PomodoroSession
from app.models.habits import Habit, HabitCheck
from app.models.journal import JournalEntry
from app.models.planner import MonthPlan, Task
from tests.factories import make_plan, make_task

API = "/api/v1"


def test_weekly_review(client, db, user_a, headers_a):
    today = local_today()
    monday = today - timedelta(days=today.weekday())
    plan = make_plan(db, user_a, monday.year, monday.month)
    make_task(db, user_a, plan, monday, is_done=True)
    make_task(db, user_a, plan, monday)
    habit = Habit(user_id=user_a.id, title="Вода")
    db.add(habit)
    db.flush()
    db.add(HabitCheck(habit_id=habit.id, date=monday))
    db.add(JournalEntry(user_id=user_a.id, title="Хороший день", text="", date=monday))
    noon = datetime.combine(monday, datetime.min.time(), tzinfo=UTC) + timedelta(hours=8)
    db.add(PomodoroSession(user_id=user_a.id, started_at=noon, duration_min=25))
    end = noon + timedelta(minutes=30)
    db.add(FocusSession(user_id=user_a.id, planned_min=30, actual_min=30, started_at=noon,
                        ended_at=end, status=FocusStatus.finished))  # fmt: skip
    db.add(WeeklyReflection(user_id=user_a.id, week_start=monday, mood=4, proud_of="Всё успели"))
    db.commit()
    client.post(f"{API}/goals/", json={"title": "Цель"}, headers=headers_a)

    body = client.get(
        f"{API}/review?week_start={monday + timedelta(days=2)}", headers=headers_a
    ).json()
    assert body["week_start"] == monday.isoformat()
    assert (body["tasks_done"], body["tasks_total"]) == (1, 2)
    assert body["habits"][0]["checks"] == 1
    assert [g["title"] for g in body["goals"]] == ["Цель"]
    assert [m["title"] for m in body["memories"]] == ["Хороший день"]
    assert body["pomodoro_minutes"] == 25 and body["focus_minutes"] == 30
    assert body["reflection"]["proud_of"] == "Всё успели"


def _away(db, user, days):
    user.profile.last_active_at = datetime.now(UTC) - timedelta(days=days)
    db.commit()


def test_reset_needed_only_after_a_break(client, db, user_a, headers_a):
    _away(db, user_a, 2)
    assert client.get(f"{API}/reset", headers=headers_a).json()["needed"] is False
    _away(db, user_a, 30)
    state = client.get(f"{API}/reset", headers=headers_a).json()
    assert state["needed"] is True and state["days_away"] >= 29
    # the offer survives further requests until the wizard is finished or skipped
    assert client.get(f"{API}/dashboard", headers=headers_a).json()["reset_needed"] is True
    assert client.post(f"{API}/reset/dismiss", headers=headers_a).status_code == 204
    assert client.get(f"{API}/reset", headers=headers_a).json()["needed"] is False


def test_reset_tasks_move_keep_delete(client, db, user_a, headers_a):
    today = local_today()
    old = date(today.year - 1, 3, 10)
    plan = make_plan(db, user_a, old.year, old.month)
    a, b, c = (make_task(db, user_a, plan, old, title=t).id for t in ("A", "B", "C"))
    overdue = client.get(f"{API}/reset", headers=headers_a).json()["overdue_tasks"]
    assert {t["title"] for t in overdue} == {"A", "B", "C"}

    moved = client.post(f"{API}/reset/tasks", json={"action": "move", "task_ids": [a]},
                        headers=headers_a).json()  # fmt: skip
    assert moved == {"action": "move", "count": 1}
    kept = client.post(f"{API}/reset/tasks", json={"action": "keep", "task_ids": [b]},
                       headers=headers_a)  # fmt: skip
    assert kept.status_code == 200
    client.post(f"{API}/reset/tasks", json={"action": "delete", "task_ids": [c]}, headers=headers_a)
    db.expire_all()
    assert db.get(Task, a).date == today
    assert db.get(Task, b).date == old
    assert db.get(Task, c) is None
    past = client.post(f"{API}/reset/tasks", json={"action": "move", "task_ids": [b],
                       "date": str(old)}, headers=headers_a)  # fmt: skip
    assert past.status_code == 400


def test_reset_keeps_bouquets(client, db, user_a, headers_a, reference):
    """§7 test 13: moving or deleting old tasks never changes a fixed bouquet."""
    today = local_today()
    old = date(today.year - 1, 3, 10)
    plan = make_plan(db, user_a, old.year, old.month)
    tasks = [make_task(db, user_a, plan, old) for _ in range(4)]
    for task in tasks[:3]:
        task.is_done = True
    db.commit()
    tasks_left = [tasks[3].id]
    client.get(f"{API}/months/{plan.id}/garden", headers=headers_a)  # fixes the bouquet
    db.refresh(plan)
    stage_before = plan.final_stage
    assert stage_before == "bud"

    client.post(f"{API}/reset/tasks", json={"action": "delete", "task_ids": tasks_left},
                headers=headers_a)  # fmt: skip
    client.post(f"{API}/reset/tasks", json={"action": "move", "task_ids": [tasks[0].id]},
                headers=headers_a)  # fmt: skip
    db.expire_all()
    assert db.get(MonthPlan, plan.id).final_stage == stage_before
    garden = client.get(f"{API}/months/{plan.id}/garden", headers=headers_a).json()
    assert garden["stage"] == stage_before
    assert db.scalars(select(MonthPlan).where(MonthPlan.user_id == user_a.id)).all()
