"""GET /dashboard (spec §3.23)."""

from datetime import UTC, datetime, timedelta

from app.core.timeutils import local_today
from app.models.focus import PomodoroSession
from app.models.habits import Habit, HabitCheck
from app.models.planner import MonthPlan
from app.models.study import Deadline, DeadlineKind
from tests.factories import make_plan, make_subject, make_task

URL = "/api/v1/dashboard"


def test_requires_login(client):
    assert client.get(URL).status_code == 401


def test_empty_dashboard(client, reference, headers_a):
    body = client.get(URL, headers=headers_a).json()
    assert body["name"] == "alice"
    assert body["tasks_today"] == [] and body["next_deadline"] is None
    assert body["month"]["id"] is None
    assert body["month"]["garden"]["stage"] == "sprout"
    assert body["month"]["garden"]["flower"] is not None  # the season's flower
    assert body["quote"]["text"]


def test_dashboard_numbers(client, db, reference, user_a, user_b, headers_a):
    today = local_today()
    plan = make_plan(db, user_a, today.year, today.month)
    make_task(db, user_a, plan, today, title="Сделано", is_done=True)
    make_task(db, user_a, plan, today, title="Осталось")
    make_task(db, user_b, make_plan(db, user_b, today.year, today.month), today)  # B's task
    subject = make_subject(db, user_a)
    db.add_all([
        Deadline(user_id=user_a.id, subject_id=subject.id, title="Экзамен",
                 kind=DeadlineKind.exam, due_date=today + timedelta(days=12)),
        Habit(user_id=user_a.id, title="Вода"),
        Habit(user_id=user_a.id, title="На паузе", is_active=False),
        PomodoroSession(user_id=user_a.id, started_at=datetime.now(UTC) - timedelta(minutes=30),
                        duration_min=25),
    ])  # fmt: skip
    db.commit()
    water = db.query(Habit).filter_by(title="Вода").one()
    db.add(HabitCheck(habit_id=water.id, date=today))
    db.commit()

    body = client.get(URL, headers=headers_a).json()
    assert [t["title"] for t in body["tasks_today"]] == ["Осталось", "Сделано"]
    assert body["tasks_done"] == 1
    assert body["next_deadline"]["days_left"] == 12
    assert body["habits_today"] == [
        {"id": water.id, "title": "Вода", "emoji": "🌷", "checked": True, "streak": 1}]  # fmt: skip
    assert body["month"]["garden"]["percent"] == 50
    assert body["month"]["garden"]["stage"] == "bud"
    assert body["focus_minutes_today"] == 25 and body["focus_minutes_week"] == 25


def test_dashboard_fixes_bouquets_of_ended_months(client, db, reference, user_a, headers_a):
    plan = make_plan(db, user_a, 2020, 1)
    client.get(URL, headers=headers_a)
    db.expire_all()
    assert db.get(MonthPlan, plan.id).final_stage == "sprout"


def test_garden_endpoint_fixes_its_ended_month(client, db, reference, user_a, headers_a):
    plan = make_plan(db, user_a, 2020, 2)
    body = client.get(f"/api/v1/months/{plan.id}/garden", headers=headers_a).json()
    assert body["is_final"] is True
    assert body["flower"] == "orchid"
