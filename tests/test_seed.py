"""scripts/seed_demo.py: reference data and the demo user (spec §7), safe to re-run."""

from datetime import date

import pytest
from sqlalchemy import func, select

from app.models.garden import Flower
from app.models.habits import Habit
from app.models.planner import MonthPlan, Quote, Task
from app.models.user import User
from scripts.seed_demo import load_demo_user, load_reference
from tests.conftest import make_user

TODAY = date(2026, 12, 25)


def count(db, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def test_seed_twice_does_not_duplicate(db):
    for _ in range(2):
        load_reference(db)
        load_demo_user(db, today=TODAY)
    assert count(db, Flower) == 8
    assert count(db, User) == 1
    assert count(db, Quote) == len(set(db.scalars(select(Quote.text))))


def test_demo_user_has_data_around_today(db):
    load_reference(db)
    user = load_demo_user(db, today=TODAY)
    plans = db.scalars(select(MonthPlan).where(MonthPlan.user_id == user.id)).all()
    assert len(plans) == 4
    finished = [p for p in plans if (p.year, p.month) != (2026, 12)]
    assert all(p.final_stage for p in finished)
    assert {p.final_stage for p in finished} == {"bloom", "bud", "stem"}
    today_tasks = db.scalar(select(func.count()).where(Task.user_id == user.id, Task.date == TODAY))
    assert today_tasks == 4
    assert count(db, Habit) == 3
    assert user.profile.display_name == "Алиса"


def test_demo_login_works(client, db):
    load_reference(db)
    load_demo_user(db, today=TODAY)
    response = client.post(
        "/api/v1/auth/login", data={"username": "demo", "password": "bloom-demo-2026"}
    )
    assert response.status_code == 200


def test_real_user_called_demo_is_not_touched(db):
    load_reference(db)
    make_user(db, "demo")
    user = db.scalar(select(User).where(User.username == "demo"))
    user.email = "real@example.com"
    db.commit()
    with pytest.raises(SystemExit):
        load_demo_user(db, today=TODAY)
    assert db.scalar(select(User).where(User.username == "demo")).email == "real@example.com"
