"""Routines (§3.6): nested steps, spec §7 test 9 (a step checks its habit), steps → tasks."""

from sqlalchemy import select

from app.models.habits import HabitCheck
from app.services import events

API = "/api/v1"


def make_routine(client, headers, steps, **extra):
    body = {"title": "Morning Routine", "steps": steps, **extra}
    response = client.post(f"{API}/routines/", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_routine_with_nested_steps(client, headers_a):
    routine = make_routine(client, headers_a, [{"title": "Стакан воды"}, {"title": "Зарядка"}])
    assert routine["icon"] == "sakura"
    assert [s["title"] for s in routine["steps"]] == ["Стакан воды", "Зарядка"]
    assert [s["order"] for s in routine["steps"]] == [0, 1]
    url = f"{API}/routines/{routine['id']}"
    updated = client.patch(url, json={"icon": "moon-star", "steps": [{"title": "Зарядка"}]},
                           headers=headers_a).json()  # fmt: skip
    assert updated["icon"] == "moon-star"
    assert [s["title"] for s in updated["steps"]] == ["Зарядка"]


def test_step_linked_to_habit_creates_check(client, db, headers_a):
    """§7 test 9."""
    habit = client.post(f"{API}/habits/", json={"title": "Вода"}, headers=headers_a).json()
    steps = [{"title": "Стакан воды", "habit_id": habit["id"]}, {"title": "Душ"}]
    routine = make_routine(client, headers_a, steps)
    step = routine["steps"][0]
    url = f"{API}/routines/{routine['id']}/steps/{step['id']}/check"
    result = client.post(url, headers=headers_a).json()
    assert result["checked"] is True and result["habit_checked"] is True
    assert result["done_today"] is False
    assert db.scalars(select(HabitCheck).where(HabitCheck.habit_id == habit["id"])).all()
    habit_now = client.get(f"{API}/habits/{habit['id']}", headers=headers_a).json()
    assert habit_now["checked_today"] is True and habit_now["streak"] == 1

    other = routine["steps"][1]["id"]
    done = client.post(f"{API}/routines/{routine['id']}/steps/{other}/check", headers=headers_a)
    assert done.json()["done_today"] is True
    assert client.get(f"{API}/routines/{routine['id']}", headers=headers_a).json()["done_today"]
    # a second call removes the step's mark
    assert client.post(url, headers=headers_a).json()["checked"] is False


def test_step_check_emits_routine_event(client, headers_a, monkeypatch):
    seen = []
    monkeypatch.setattr(events, "_handlers", [lambda db, user, e: seen.append(e) or []])
    routine = make_routine(client, headers_a, [{"title": "Шаг"}])
    client.post(f"{API}/routines/{routine['id']}/steps/{routine['steps'][0]['id']}/check",
                headers=headers_a)  # fmt: skip
    assert seen == ["routine"]


def test_unknown_step_is_404(client, headers_a):
    routine = make_routine(client, headers_a, [{"title": "Шаг"}])
    url = f"{API}/routines/{routine['id']}/steps/999999/check"
    assert client.post(url, headers=headers_a).status_code == 404


def test_other_users_habit_in_step_is_400(client, headers_a, headers_b):
    habit_b = client.post(f"{API}/habits/", json={"title": "B"}, headers=headers_b).json()
    body = {"title": "R", "steps": [{"title": "S", "habit_id": habit_b["id"]}]}
    assert client.post(f"{API}/routines/", json=body, headers=headers_a).status_code == 400


def test_steps_to_tasks(client, headers_a):
    routine = make_routine(
        client, headers_a, [{"title": "Повторить слова"}, {"title": "Прочитать главу"}]
    )
    response = client.post(f"{API}/routines/{routine['id']}/to-tasks", json={"date": "2026-05-04"},
                           headers=headers_a)  # fmt: skip
    assert response.status_code == 201
    assert [t["title"] for t in response.json()["tasks"]] == ["Повторить слова", "Прочитать главу"]
    tasks = client.get(f"{API}/tasks/?date=2026-05-04", headers=headers_a).json()
    assert tasks["total"] == 2
