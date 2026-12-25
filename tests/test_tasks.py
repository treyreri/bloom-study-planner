"""Tasks (spec §3.3, §5.2, §7 tests 4 and 7)."""

from datetime import date, timedelta

import pytest

from app.core.timeutils import local_today
from app.models.planner import Priority
from tests.factories import make_plan, make_subject, make_task

URL = "/api/v1/tasks/"


# --- test 7 -------------------------------------------------------------------


def test_toggle_changes_is_done_and_done_at(client, db, user_a, headers_a):
    task = make_task(db, user_a, make_plan(db, user_a, 2099, 5))
    done = client.post(f"{URL}{task.id}/toggle", headers=headers_a).json()
    assert done["is_done"] is True and done["done_at"] is not None
    undone = client.post(f"{URL}{task.id}/toggle", headers=headers_a).json()
    assert undone["is_done"] is False and undone["done_at"] is None


def test_patch_is_done_sets_done_at(client, db, user_a, headers_a):
    task = make_task(db, user_a, make_plan(db, user_a, 2099, 5))
    body = client.patch(f"{URL}{task.id}", json={"is_done": True}, headers=headers_a).json()
    assert body["done_at"] is not None


def test_done_at_is_read_only(client, db, user_a, headers_a):
    task = make_task(db, user_a, make_plan(db, user_a, 2099, 5))
    body = client.patch(f"{URL}{task.id}", json={"done_at": "2020-01-01T00:00:00Z"},
                        headers=headers_a).json()  # fmt: skip
    assert body["done_at"] is None


# --- test 4 -------------------------------------------------------------------


def test_cannot_link_task_to_other_users_subject_or_month(client, db, user_b, headers_a):
    foreign_subject = make_subject(db, user_b)
    foreign_plan = make_plan(db, user_b, 2099, 5)
    base = {"title": "Чужое", "date": "2099-05-10"}
    by_subject = client.post(URL, json=base | {"subject_id": foreign_subject.id}, headers=headers_a)
    by_plan = client.post(URL, json=base | {"month_plan_id": foreign_plan.id}, headers=headers_a)
    assert by_subject.status_code == 400
    assert by_plan.status_code == 400


def test_cannot_patch_task_to_other_users_subject(client, db, user_a, user_b, headers_a):
    task = make_task(db, user_a, make_plan(db, user_a, 2099, 5))
    foreign_subject = make_subject(db, user_b)
    response = client.patch(f"{URL}{task.id}", json={"subject_id": foreign_subject.id},
                            headers=headers_a)  # fmt: skip
    assert response.status_code == 400


# --- creating and moving ----------------------------------------------------------


def test_month_plan_is_created_from_date_when_omitted(client, headers_a):
    task = client.post(URL, json={"title": "Конспект", "date": "2099-06-15"}, headers=headers_a)
    assert task.status_code == 201
    plan = client.get(f"/api/v1/months/{task.json()['month_plan_id']}", headers=headers_a).json()
    assert (plan["year"], plan["month"], plan["title"]) == (2099, 6, "Июнь 2099")


def test_date_must_be_inside_month_plan(client, db, user_a, headers_a):
    plan = make_plan(db, user_a, 2099, 5)
    response = client.post(URL, json={"title": "X", "date": "2099-06-01", "month_plan_id": plan.id},
                           headers=headers_a)  # fmt: skip
    assert response.status_code == 400


def test_changing_date_moves_task_to_that_months_plan(client, db, user_a, headers_a):
    task = make_task(db, user_a, make_plan(db, user_a, 2099, 5))
    body = client.patch(f"{URL}{task.id}", json={"date": "2099-07-02"}, headers=headers_a).json()
    plan = client.get(f"/api/v1/months/{body['month_plan_id']}", headers=headers_a).json()
    assert plan["month"] == 7


def test_missing_title_and_bad_priority(client, headers_a):
    assert client.post(URL, json={"date": "2099-05-01"}, headers=headers_a).status_code == 422
    bad = {"title": "X", "date": "2099-05-01", "priority": "urgent"}
    assert client.post(URL, json=bad, headers=headers_a).status_code == 422


def test_move_tomorrow(client, db, user_a, headers_a):
    day = date(2099, 5, 10)
    task = make_task(db, user_a, make_plan(db, user_a, 2099, 5), day)
    body = client.post(f"{URL}{task.id}/move-tomorrow", headers=headers_a).json()
    assert body["date"] == "2099-05-11"


def test_overdue_task_moves_to_tomorrow(client, db, user_a, headers_a):
    today = local_today()
    old = today - timedelta(days=3)
    task = make_task(db, user_a, make_plan(db, user_a, old.year, old.month), old)
    body = client.post(f"{URL}{task.id}/move-tomorrow", headers=headers_a).json()
    assert body["date"] == (today + timedelta(days=1)).isoformat()


def test_move_tomorrow_across_month_end(client, db, user_a, headers_a):
    task = make_task(db, user_a, make_plan(db, user_a, 2099, 1), date(2099, 1, 31))
    body = client.post(f"{URL}{task.id}/move-tomorrow", headers=headers_a).json()
    assert body["date"] == "2099-02-01"
    plan = client.get(f"/api/v1/months/{body['month_plan_id']}", headers=headers_a).json()
    assert plan["month"] == 2


def test_finished_task_is_not_moved(client, db, user_a, headers_a):
    task = make_task(db, user_a, make_plan(db, user_a, 2099, 5), is_done=True)
    assert client.post(f"{URL}{task.id}/move-tomorrow", headers=headers_a).status_code == 400


# --- lists ------------------------------------------------------------------------


def test_today_endpoint(client, db, user_a, headers_a):
    today = local_today()
    plan = make_plan(db, user_a, today.year, today.month)
    make_task(db, user_a, plan, today, title="Сегодня")
    other = today + timedelta(days=1) if today.day < 28 else today - timedelta(days=1)
    make_task(db, user_a, plan, other, title="Не сегодня")
    titles = [t["title"] for t in client.get(f"{URL}today", headers=headers_a).json()]
    assert titles == ["Сегодня"]


def test_overdue_filter(client, db, user_a, headers_a):
    old = local_today() - timedelta(days=40)
    old_plan = make_plan(db, user_a, old.year, old.month)
    make_task(db, user_a, old_plan, old, title="Просрочена")
    make_task(db, user_a, old_plan, old, title="Сделана", is_done=True)
    make_task(db, user_a, make_plan(db, user_a, 2099, 5), title="Будущая")
    overdue = client.get(URL, params={"overdue": True}, headers=headers_a).json()["items"]
    assert [t["title"] for t in overdue] == ["Просрочена"]
    not_overdue = client.get(URL, params={"overdue": False}, headers=headers_a).json()["items"]
    assert {t["title"] for t in not_overdue} == {"Сделана", "Будущая"}


def test_week_filter(client, db, user_a, headers_a):
    plan = make_plan(db, user_a, 2099, 5)
    for day in (3, 4, 9, 10, 11):
        make_task(db, user_a, plan, date(2099, 5, day), title=str(day))
    params = {"date_from": "2099-05-04", "date_to": "2099-05-10"}
    items = client.get(URL, params=params, headers=headers_a).json()["items"]
    assert [t["title"] for t in items] == ["4", "9", "10"]


def test_ordering_by_priority_is_not_alphabetical(client, db, user_a, headers_a):
    plan = make_plan(db, user_a, 2099, 5)
    for priority in (Priority.mid, Priority.high, Priority.low):
        make_task(db, user_a, plan, title=priority.value, priority=priority)
    asc = client.get(URL, params={"ordering": "priority"}, headers=headers_a).json()["items"]
    desc = client.get(URL, params={"ordering": "-priority"}, headers=headers_a).json()["items"]
    assert [t["title"] for t in asc] == ["low", "mid", "high"]
    assert [t["title"] for t in desc] == ["high", "mid", "low"]


def test_filter_by_subject_and_priority(client, db, user_a, headers_a):
    plan = make_plan(db, user_a, 2099, 5)
    sql = make_subject(db, user_a, "SQL")
    make_task(db, user_a, plan, title="sql-high", subject_id=sql.id, priority=Priority.high)
    make_task(db, user_a, plan, title="sql-low", subject_id=sql.id, priority=Priority.low)
    make_task(db, user_a, plan, title="none-high", priority=Priority.high)
    params = {"subject_id": sql.id, "priority": "high"}
    items = client.get(URL, params=params, headers=headers_a).json()["items"]
    assert [t["title"] for t in items] == ["sql-high"]
    assert items[0]["subject"]["name"] == "SQL"


def test_search_by_title_is_case_insensitive(client, db, user_a, headers_a):
    plan = make_plan(db, user_a, 2099, 5)
    make_task(db, user_a, plan, title="Конспект по SQL")
    make_task(db, user_a, plan, title="Зал")
    items = client.get(URL, params={"search": "sql"}, headers=headers_a).json()["items"]
    assert [t["title"] for t in items] == ["Конспект по SQL"]


@pytest.mark.parametrize(("page", "count"), [(1, 20), (2, 5)])
def test_pagination_is_20_per_page(client, db, user_a, headers_a, page, count):
    plan = make_plan(db, user_a, 2099, 5)
    for i in range(25):
        make_task(db, user_a, plan, title=f"t{i}")
    body = client.get(URL, params={"page": page}, headers=headers_a).json()
    assert (len(body["items"]), body["total"], body["page"], body["pages"]) == (count, 25, page, 2)
