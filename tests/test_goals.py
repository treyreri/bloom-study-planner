"""Goal Journey (§3.19): spec §7 tests 4 (milestone) and 11 (progress)."""

from datetime import date

from tests.factories import make_plan, make_task

API = "/api/v1"


def make_goal(client, headers, title="Сдать сессию"):
    response = client.post(f"{API}/goals/", json={"title": title}, headers=headers)
    assert response.status_code == 201
    return response.json()


def make_milestone(client, headers, goal_id, title="Этап", **extra):
    body = {"goal_id": goal_id, "title": title, **extra}
    response = client.post(f"{API}/milestones/", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_goal_crud(client, headers_a):
    goal = make_goal(client, headers_a)
    assert goal["progress"] == 0 and goal["status"] == "active"
    assert goal["start_date"]  # defaults to today
    url = f"{API}/goals/{goal['id']}"
    assert (
        client.patch(url, json={"title": "Сдать сессию на отлично"}, headers=headers_a).json()[
            "title"
        ]
        == "Сдать сессию на отлично"
    )
    assert client.delete(url, headers=headers_a).status_code == 204
    assert client.get(url, headers=headers_a).status_code == 404


def test_due_date_before_start_is_400(client, headers_a):
    body = {"title": "Цель", "start_date": "2026-05-10", "due_date": "2026-05-01"}
    assert client.post(f"{API}/goals/", json=body, headers=headers_a).status_code == 400


def test_milestone_and_goal_progress_by_tasks(client, db, user_a, headers_a):
    """§7 test 11: milestone progress by its done tasks, goal progress by milestones."""
    goal = make_goal(client, headers_a)
    first = make_milestone(client, headers_a, goal["id"], "Теория")
    second = make_milestone(client, headers_a, goal["id"], "Практика")
    assert second["order"] == 1
    plan = make_plan(db, user_a, 2026, 5)
    tasks = [make_task(db, user_a, plan, milestone_id=first["id"]) for _ in range(4)]
    for task in tasks[:3]:
        client.post(f"{API}/tasks/{task.id}/toggle", headers=headers_a)
    make_task(db, user_a, plan, milestone_id=second["id"])

    journey = client.get(f"{API}/goals/{goal['id']}/journey", headers=headers_a).json()
    by_title = {m["title"]: m for m in journey["milestones"]}
    assert by_title["Теория"]["progress"] == 75
    assert (by_title["Теория"]["tasks_done"], by_title["Теория"]["tasks_total"]) == (3, 4)
    assert len(by_title["Теория"]["tasks"]) == 4
    assert by_title["Практика"]["progress"] == 0
    # v5.0: goal progress = share of complete milestones (none yet: 3 of 4 tasks is not complete)
    assert journey["goal"]["progress"] == 0 and journey["goal"]["milestones_done"] == 0
    client.post(f"{API}/tasks/{tasks[3].id}/toggle", headers=headers_a)
    goal_now = client.get(f"{API}/goals/{goal['id']}", headers=headers_a).json()
    assert goal_now["progress"] == 50 and goal_now["milestones_done"] == 1
    filtered = client.get(f"{API}/tasks/?milestone_id={first['id']}", headers=headers_a).json()
    assert filtered["total"] == 4


def test_milestone_without_tasks_counts_by_status(client, headers_a):
    goal = make_goal(client, headers_a)
    milestone = make_milestone(client, headers_a, goal["id"])
    url = f"{API}/milestones/{milestone['id']}"
    assert client.patch(url, json={"status": "done"}, headers=headers_a).json()["progress"] == 100
    goal = client.get(f"{API}/goals/{goal['id']}", headers=headers_a).json()
    assert goal["progress"] == 100
    assert (goal["milestones_done"], goal["milestones_total"]) == (1, 1)


def test_task_cannot_use_other_users_milestone(client, headers_a, headers_b):
    """§7 test 4 (milestone part): 400 for a milestone of someone else's goal."""
    goal_b = make_goal(client, headers_b)
    milestone_b = make_milestone(client, headers_b, goal_b["id"])
    body = {"title": "Задача", "date": "2026-05-04", "milestone_id": milestone_b["id"]}
    assert client.post(f"{API}/tasks/", json=body, headers=headers_a).status_code == 400
    own = client.post(f"{API}/tasks/", json={"title": "Т", "date": "2026-05-04"}, headers=headers_a)
    url = f"{API}/tasks/{own.json()['id']}"
    assert (
        client.patch(url, json={"milestone_id": milestone_b["id"]}, headers=headers_a).status_code
        == 400
    )
    # and the milestone cannot be created under someone else's goal
    body = {"goal_id": goal_b["id"], "title": "Чужой"}
    assert client.post(f"{API}/milestones/", json=body, headers=headers_a).status_code == 400


def test_deleting_milestone_keeps_tasks(client, db, user_a, headers_a):
    goal = make_goal(client, headers_a)
    milestone = make_milestone(client, headers_a, goal["id"])
    task = make_task(db, user_a, make_plan(db, user_a, 2026, 5), milestone_id=milestone["id"])
    assert (
        client.delete(f"{API}/milestones/{milestone['id']}", headers=headers_a).status_code == 204
    )
    body = client.get(f"{API}/tasks/?date={date(2026, 5, 1)}", headers=headers_a).json()
    assert [t["id"] for t in body["items"]] == [task.id]
    assert body["items"][0]["milestone_id"] is None


def test_braindump_to_goal(client, headers_a):
    """§7 test 12, the goal type."""
    item = client.post(f"{API}/braindump/", json={"text": "Выучить испанский"}, headers=headers_a)
    result = client.post(f"{API}/braindump/{item.json()['id']}/convert", json={"type": "goal"},
                         headers=headers_a).json()  # fmt: skip
    assert result["type"] == "goal"
    assert result["url"] == f"/goals/{result['id']}/"
    goal = client.get(f"{API}/goals/{result['id']}", headers=headers_a).json()
    assert goal["title"] == "Выучить испанский"
    assert result["item"]["is_processed"] is True


# --- v5.0: long-term and measurable goals (§3.19, §7 test 26) -----------------------------


def test_long_term_filter_and_month_change(client, db, user_a, headers_a):
    """A two-year goal is listed under «Долгосрочные» whatever the month; old goals are not."""
    plan = make_plan(db, user_a, 2026, 12)
    body = {"title": "Арабский до C1 за два года", "long_term": True, "start_date": "2026-12-01",
            "due_date": "2028-12-01", "month_plan_id": plan.id}  # fmt: skip
    long_goal = client.post(f"{API}/goals/", json=body, headers=headers_a).json()
    for level in ("A1", "A2", "B1", "B2", "C1"):
        make_milestone(client, headers_a, long_goal["id"], level)
    ordinary = make_goal(client, headers_a, "Обычная")
    assert ordinary["long_term"] is False
    listed = client.get(f"{API}/goals/", params={"long_term": True}, headers=headers_a).json()
    assert [g["id"] for g in listed] == [long_goal["id"]]
    # the next month starts (a new plan): the goal and its milestones are still there
    make_plan(db, user_a, 2027, 1)
    again = client.get(f"{API}/goals/", params={"long_term": True}, headers=headers_a).json()
    assert again[0]["milestones_total"] == 5
    # manual milestones without tasks: A1 done by hand → 1 of 5
    first = client.get(f"{API}/goals/{long_goal['id']}/journey", headers=headers_a).json()
    a1 = first["milestones"][0]["id"]
    client.patch(f"{API}/milestones/{a1}", json={"status": "done"}, headers=headers_a)
    assert client.get(f"{API}/goals/{long_goal['id']}", headers=headers_a).json()["progress"] == 20


def test_measurable_goal_decrease(client, headers_a):
    """100 → 80 with current 90 gives 50 %; values above and below are clamped to 0–100."""
    body = {"title": "Вес", "initial": 100, "target": 80, "current": 90, "unit": "кг"}
    goal = client.post(f"{API}/goals/", json=body, headers=headers_a).json()
    assert goal["measurable"] is True and goal["progress"] == 50
    url = f"{API}/goals/{goal['id']}"
    assert client.patch(url, json={"current": 70}, headers=headers_a).json()["progress"] == 100
    assert client.patch(url, json={"current": 110}, headers=headers_a).json()["progress"] == 0
    # milestones do not change the progress of a measurable goal
    make_milestone(client, headers_a, goal["id"], "Этап", status="done")
    assert client.get(url, headers=headers_a).json()["progress"] == 0


def test_measurable_goal_growth_and_default_current(client, headers_a):
    body = {"title": "Слова", "initial": 0, "target": 2000, "unit": "слов"}
    goal = client.post(f"{API}/goals/", json=body, headers=headers_a).json()
    assert goal["current"] == 0 and goal["progress"] == 0
    url = f"{API}/goals/{goal['id']}"
    assert client.patch(url, json={"current": 500}, headers=headers_a).json()["progress"] == 25


def test_zero_denominator_is_rejected(client, headers_a):
    body = {"title": "Ноль", "initial": 5, "target": 5}
    assert client.post(f"{API}/goals/", json=body, headers=headers_a).status_code == 400
    goal = client.post(f"{API}/goals/", json={"title": "Ок", "initial": 1, "target": 5},
                       headers=headers_a).json()  # fmt: skip
    url = f"{API}/goals/{goal['id']}"
    assert client.patch(url, json={"target": 1}, headers=headers_a).status_code == 400
    only_start = {"title": "Пол", "initial": 3}
    assert client.post(f"{API}/goals/", json=only_start, headers=headers_a).status_code == 400
