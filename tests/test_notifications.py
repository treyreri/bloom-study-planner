"""The notification bell (old Django NotificationsTests, ported): groups and owner-only data."""

from datetime import timedelta

from sqlalchemy import select

from app.core.timeutils import local_today
from app.models.planner import MonthPlan
from app.models.study import Deadline, DeadlineKind, Subject
from tests.factories import make_plan, make_task

URL = "/api/v1/notifications/"


def deadline(db, user, days, title):
    subject = db.scalar(select(Subject).where(Subject.user_id == user.id, Subject.name == "SQL"))
    if subject is None:
        subject = Subject(user_id=user.id, name="SQL")
        db.add(subject)
        db.commit()
    item = Deadline(user_id=user.id, subject_id=subject.id, title=title, kind=DeadlineKind.test,
                    due_date=local_today() + timedelta(days=days))  # fmt: skip
    db.add(item)
    db.commit()
    return item


def task(db, user, days, title, done=False):
    day = local_today() + timedelta(days=days)
    query = select(MonthPlan).where(
        MonthPlan.user_id == user.id, MonthPlan.year == day.year, MonthPlan.month == day.month
    )
    plan = db.scalar(query)
    plan = plan or make_plan(db, user, day.year, day.month)
    return make_task(db, user, plan, day, title=title, is_done=done)


def test_requires_login(client):
    assert client.get(URL).status_code == 401


def test_empty(client, user_a, headers_a):
    data = client.get(URL, headers=headers_a).json()
    assert data["date"] == local_today().isoformat()
    for key in ("upcoming_deadlines", "overdue_deadlines", "overdue_tasks", "today_tasks"):
        assert data[key] == []
    assert data["overdue_tasks_count"] == 0


def test_groups(client, db, user_a, headers_a):
    deadline(db, user_a, 2, "Зачёт скоро")
    deadline(db, user_a, 0, "Сегодня")
    deadline(db, user_a, 30, "Далеко")  # beyond 14 days: not shown
    deadline(db, user_a, -3, "Прошёл")
    deadline(db, user_a, -10, "Давно прошёл")  # older than a week: not shown
    task(db, user_a, -2, "Просрочена")
    task(db, user_a, -1, "Сделана", done=True)
    task(db, user_a, 0, "Сегодня открыта")
    task(db, user_a, 0, "Сегодня сделана", done=True)
    task(db, user_a, 1, "Завтра")

    data = client.get(URL, headers=headers_a).json()

    def titles(key):
        return [item["title"] for item in data[key]]

    assert titles("upcoming_deadlines") == ["Сегодня", "Зачёт скоро"]
    assert [d["days_left"] for d in data["upcoming_deadlines"]] == [0, 2]
    assert titles("overdue_deadlines") == ["Прошёл"]
    assert data["overdue_deadlines"][0]["days_left"] == -3
    assert titles("overdue_tasks") == ["Просрочена"]
    assert data["overdue_tasks_count"] == 1
    assert titles("today_tasks") == ["Сегодня открыта"]
    assert data["upcoming_deadlines"][0]["subject"]["name"] == "SQL"


def test_overdue_tasks_are_limited_but_counted(client, db, user_a, headers_a):
    for n in range(23):
        task(db, user_a, -1 - n % 3, f"Просрочка {n}")
    data = client.get(URL, headers=headers_a).json()
    assert len(data["overdue_tasks"]) == 20 and data["overdue_tasks_count"] == 23


def test_user_a_does_not_see_user_b(client, db, user_a, user_b, headers_a):
    deadline(db, user_b, 1, "Дедлайн Беллы")
    deadline(db, user_b, -1, "Прошедший Беллы")
    task(db, user_b, -1, "Просрочка Беллы")
    task(db, user_b, 0, "Задача Беллы")
    deadline(db, user_a, 1, "Дедлайн Алисы")

    data = client.get(URL, headers=headers_a).json()
    assert [d["title"] for d in data["upcoming_deadlines"]] == ["Дедлайн Алисы"]
    assert data["overdue_deadlines"] == [] and data["overdue_tasks"] == []
    assert data["overdue_tasks_count"] == 0 and data["today_tasks"] == []


def test_read_only(client, headers_a):
    assert client.post(URL, json={}, headers=headers_a).status_code == 405
