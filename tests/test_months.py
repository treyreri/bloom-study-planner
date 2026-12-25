"""Month plans (spec §3.2, §7 test 3)."""

from datetime import date

from tests.factories import make_plan, make_task

URL = "/api/v1/months/"


def payload(**extra):
    return {"year": 2099, "month": 11, "title": "Ноябрь — сессия!"} | extra


def test_create_month(client, headers_a):
    response = client.post(URL, json=payload(focus_goals=["SQL", " ", "Английский"]),
                           headers=headers_a)  # fmt: skip
    assert response.status_code == 201
    body = response.json()
    assert body["focus_goals"] == ["SQL", "Английский"]
    assert body["final_stage"] is None


def test_duplicate_month_is_409(client, headers_a):
    assert client.post(URL, json=payload(), headers=headers_a).status_code == 201
    response = client.post(URL, json=payload(title="Ещё раз"), headers=headers_a)
    assert response.status_code == 409


def test_other_user_can_have_same_month(client, headers_a, headers_b):
    assert client.post(URL, json=payload(), headers=headers_a).status_code == 201
    assert client.post(URL, json=payload(), headers=headers_b).status_code == 201


def test_invalid_month_and_too_many_focus_goals(client, headers_a):
    assert client.post(URL, json=payload(month=13), headers=headers_a).status_code == 422
    goals = ["a", "b", "c", "d"]
    assert client.post(URL, json=payload(focus_goals=goals), headers=headers_a).status_code == 422


def test_final_stage_and_month_cannot_be_set_by_client(client, headers_a):
    plan = client.post(URL, json=payload(final_stage="bloom"), headers=headers_a).json()
    assert plan["final_stage"] is None
    changed = client.patch(f"{URL}{plan['id']}", json={"month": 5, "title": "Новое"},
                           headers=headers_a).json()  # fmt: skip
    assert (changed["month"], changed["title"]) == (11, "Новое")


def test_patch_with_null_title_keeps_title(client, headers_a):
    plan = client.post(URL, json=payload(), headers=headers_a).json()
    response = client.patch(f"{URL}{plan['id']}", json={"title": None}, headers=headers_a)
    assert response.status_code == 200
    assert response.json()["title"] == "Ноябрь — сессия!"


def test_calendar_counts_tasks_per_day(client, db, user_a, headers_a):
    plan = make_plan(db, user_a, 2099, 11)
    make_task(db, user_a, plan, date(2099, 11, 3), is_done=True)
    make_task(db, user_a, plan, date(2099, 11, 3))
    make_task(db, user_a, plan, date(2099, 11, 20))
    body = client.get(f"{URL}{plan.id}/calendar", headers=headers_a).json()
    assert body["days"] == [
        {"date": "2099-11-03", "total": 2, "done": 1},
        {"date": "2099-11-20", "total": 1, "done": 0},
    ]


def test_list_is_newest_first(client, db, user_a, headers_a):
    make_plan(db, user_a, 2099, 1)
    make_plan(db, user_a, 2099, 3)
    months = [m["month"] for m in client.get(URL, headers=headers_a).json()]
    assert months == [3, 1]


def test_delete_month_removes_its_tasks(client, db, user_a, headers_a):
    plan = make_plan(db, user_a, 2099, 11)
    task = make_task(db, user_a, plan)
    assert client.delete(f"{URL}{plan.id}", headers=headers_a).status_code == 204
    assert client.get(f"/api/v1/tasks/{task.id}", headers=headers_a).status_code == 404
