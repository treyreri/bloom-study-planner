"""Subjects, deadlines, schedule (spec §3.4, §5.3)."""

from datetime import timedelta

from app.core.timeutils import local_today
from app.models.planner import Task
from tests.factories import make_plan, make_subject, make_task


def test_subject_crud_and_duplicate_name(client, headers_a):
    created = client.post("/api/v1/subjects/", json={"name": "SQL", "teacher": "Иванова"},
                          headers=headers_a)  # fmt: skip
    assert created.status_code == 201
    duplicate = client.post("/api/v1/subjects/", json={"name": "sql"}, headers=headers_a)
    assert duplicate.status_code == 409
    subject_id = created.json()["id"]
    patched = client.patch(f"/api/v1/subjects/{subject_id}", json={"color": "#A8002E"},
                           headers=headers_a)  # fmt: skip
    assert patched.json()["color"] == "#A8002E"
    bad_color = client.patch(f"/api/v1/subjects/{subject_id}", json={"color": "pink"},
                             headers=headers_a)  # fmt: skip
    assert bad_color.status_code == 422


def test_deleting_subject_keeps_tasks_and_removes_deadlines(client, db, user_a, headers_a):
    subject = make_subject(db, user_a)
    task = make_task(db, user_a, make_plan(db, user_a, 2099, 5), subject_id=subject.id)
    payload = {"subject_id": subject.id, "title": "Экзамен", "kind": "exam",
               "due_date": "2099-06-01"}  # fmt: skip
    deadline = client.post("/api/v1/deadlines/", json=payload, headers=headers_a).json()
    assert client.delete(f"/api/v1/subjects/{subject.id}", headers=headers_a).status_code == 204
    db.expire_all()
    assert db.get(Task, task.id).subject_id is None
    assert client.get(f"/api/v1/deadlines/{deadline['id']}", headers=headers_a).status_code == 404


def test_deadlines_sorted_and_upcoming(client, db, user_a, headers_a):
    subject = make_subject(db, user_a)
    today = local_today()
    for days in (10, -2, 3, 0, 30):
        client.post("/api/v1/deadlines/", json={
            "subject_id": subject.id, "title": f"d{days}", "kind": "homework",
            "due_date": (today + timedelta(days=days)).isoformat()}, headers=headers_a)  # fmt: skip
    listed = [d["title"] for d in client.get("/api/v1/deadlines/", headers=headers_a).json()]
    assert listed == ["d-2", "d0", "d3", "d10", "d30"]
    upcoming = client.get("/api/v1/deadlines/upcoming", headers=headers_a).json()
    assert [(d["title"], d["days_left"]) for d in upcoming] == [("d0", 0), ("d3", 3), ("d10", 10)]
    assert upcoming[0]["subject"]["name"] == "SQL"


def test_deadline_with_foreign_subject_is_400(client, db, user_b, headers_a):
    foreign = make_subject(db, user_b)
    payload = {"subject_id": foreign.id, "title": "X", "kind": "exam", "due_date": "2099-06-01"}
    response = client.post("/api/v1/deadlines/", json=payload, headers=headers_a)
    assert response.status_code == 400


def test_schedule_order_and_validation(client, db, user_a, headers_a):
    subject = make_subject(db, user_a)
    url = "/api/v1/schedule/"
    slot = {"subject_id": subject.id, "weekday": 2, "start_time": "13:00", "end_time": "14:30"}
    client.post(url, json=slot, headers=headers_a)
    client.post(url, json=slot | {"weekday": 0, "start_time": "09:00", "end_time": "10:30"},
                headers=headers_a)  # fmt: skip
    listed = client.get(url, headers=headers_a).json()
    assert [s["weekday"] for s in listed] == [0, 2]
    sunday = slot | {"weekday": 6}
    reversed_time = slot | {"start_time": "15:00"}
    assert client.post(url, json=sunday, headers=headers_a).status_code == 422
    assert client.post(url, json=reversed_time, headers=headers_a).status_code == 422
    patch = client.patch(f"{url}{listed[0]['id']}", json={"end_time": "08:00"}, headers=headers_a)
    assert patch.status_code == 400
