"""Habits (spec §3.5, §7 test 8)."""

from datetime import date, timedelta

import pytest

from app.core.timeutils import local_today
from app.models.habits import Habit, HabitCheck
from app.services import habits

URL = "/api/v1/habits/"


def make_habit(db, user, title="Вода", **extra):
    habit = Habit(user_id=user.id, title=title, **extra)
    db.add(habit)
    db.commit()
    return habit


def check_days(db, habit, days):
    db.add_all(HabitCheck(habit_id=habit.id, date=day) for day in days)
    db.commit()


TODAY = date(2026, 12, 25)


def ago(n):
    return TODAY - timedelta(days=n)


# --- test 8 -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("days_ago", "expected"),
    [
        ([], 0),
        ([0], 1),
        ([0, 1, 2], 3),
        ([1, 2, 3], 3),            # today not checked yet: the streak still counts
        ([0, 1, 3, 4, 5], 2),      # a missed day ends the streak
        ([2, 3, 4], 0),            # yesterday missed: no streak
        ([0, 2, 3, 4, 5, 6], 1),
    ],
)  # fmt: skip
def test_streak_with_gaps(db, user_a, days_ago, expected):
    habit = make_habit(db, user_a)
    check_days(db, habit, [ago(n) for n in days_ago])
    assert habits.streak(db, habit.id, TODAY) == expected


def test_streaks_of_several_habits_in_one_query(db, user_a):
    water, gym = make_habit(db, user_a, "Вода"), make_habit(db, user_a, "Зал")
    check_days(db, water, [ago(0), ago(1)])
    check_days(db, gym, [ago(3)])
    assert habits.streaks(db, [water.id, gym.id], TODAY) == {water.id: 2, gym.id: 0}


def test_future_checks_do_not_count(db, user_a):
    habit = make_habit(db, user_a)
    check_days(db, habit, [ago(0), TODAY + timedelta(days=1)])
    assert habits.streak(db, habit.id, TODAY) == 1


# --- API ----------------------------------------------------------------------


def test_check_twice_removes_the_check(client, db, user_a, headers_a):
    habit = make_habit(db, user_a)
    first = client.post(f"{URL}{habit.id}/check", headers=headers_a).json()
    assert first["checked"] is True and first["streak"] == 1
    assert first["date"] == local_today().isoformat()
    second = client.post(f"{URL}{habit.id}/check", headers=headers_a).json()
    assert second["checked"] is False and second["streak"] == 0


def test_check_a_past_day_and_streak_endpoint(client, db, user_a, headers_a):
    habit = make_habit(db, user_a)
    yesterday = (local_today() - timedelta(days=1)).isoformat()
    client.post(f"{URL}{habit.id}/check", json={"date": yesterday}, headers=headers_a)
    body = client.get(f"{URL}{habit.id}/streak", headers=headers_a).json()
    assert body == {"habit_id": habit.id, "streak": 1}


def test_future_day_cannot_be_checked(client, db, user_a, headers_a):
    habit = make_habit(db, user_a)
    tomorrow = (local_today() + timedelta(days=1)).isoformat()
    response = client.post(f"{URL}{habit.id}/check", json={"date": tomorrow}, headers=headers_a)
    assert response.status_code == 400


def test_list_has_month_checks_and_today(client, db, user_a, headers_a):
    habit = make_habit(db, user_a)
    check_days(db, habit, [date(2099, 3, 2), date(2099, 3, 5), date(2099, 4, 1)])
    body = client.get(URL, params={"year": 2099, "month": 3}, headers=headers_a).json()
    assert body[0]["checks"] == ["2099-03-02", "2099-03-05"]
    assert body[0]["checked_today"] is False


def test_create_pause_and_delete(client, headers_a):
    created = client.post(URL, json={"title": "20 французских слов", "emoji": "📖"},
                          headers=headers_a)  # fmt: skip
    assert created.status_code == 201
    habit_id = created.json()["id"]
    paused = client.patch(f"{URL}{habit_id}", json={"is_active": False}, headers=headers_a)
    assert paused.json()["is_active"] is False
    assert client.delete(f"{URL}{habit_id}", headers=headers_a).status_code == 204
