"""Focus Mode (§3.8): spec §7 test 10 — the actual time excludes pauses."""

from datetime import UTC, datetime, timedelta

import pytest

from app.services import focus
from tests.factories import make_plan, make_task

API = "/api/v1"


@pytest.fixture
def clock(monkeypatch):
    """A controllable utc_now for the Focus Mode service."""
    state = {"now": datetime(2026, 5, 4, 9, 0, tzinfo=UTC)}
    monkeypatch.setattr(focus, "utc_now", lambda: state["now"])

    def advance(minutes):
        state["now"] += timedelta(minutes=minutes)

    return advance


@pytest.fixture
def task(db, user_a):
    return make_task(db, user_a, make_plan(db, user_a, 2026, 5), title="Курсовая, глава 2")


def test_actual_time_excludes_pauses(client, headers_a, task, clock):
    created = client.post(f"{API}/focus-sessions/", json={"task_id": task.id, "planned_min": 50},
                          headers=headers_a)  # fmt: skip
    assert created.status_code == 201
    session = created.json()
    assert session["status"] == "active" and session["task_title"] == "Курсовая, глава 2"
    url = f"{API}/focus-sessions/{session['id']}"
    clock(20)
    assert client.post(f"{url}/pause", headers=headers_a).json()["status"] == "paused"
    clock(10)  # paused: not counted
    resumed = client.post(f"{url}/pause", headers=headers_a).json()
    assert resumed["status"] == "active" and resumed["paused_total_sec"] == 600
    clock(15)
    finished = client.post(f"{url}/finish", headers=headers_a).json()
    assert finished["status"] == "finished"
    assert finished["actual_min"] == 35  # 45 minutes passed, 10 of them on pause
    assert client.post(f"{url}/finish", headers=headers_a).status_code == 400
    assert client.post(f"{url}/pause", headers=headers_a).status_code == 400


def test_finish_while_paused_and_early(client, headers_a, task, clock):
    session = client.post(f"{API}/focus-sessions/", json={"task_id": task.id, "planned_min": 50},
                          headers=headers_a).json()  # fmt: skip
    url = f"{API}/focus-sessions/{session['id']}"
    clock(12)
    client.post(f"{url}/pause", headers=headers_a)
    clock(30)
    finished = client.post(f"{url}/finish", headers=headers_a).json()
    assert finished["actual_min"] == 12


def test_stats_by_task(client, headers_a, task, clock, monkeypatch):
    from app.services import stats

    monkeypatch.setattr(stats, "local_today", lambda: datetime(2026, 5, 4).date())
    for minutes in (25, 15):
        session = client.post(f"{API}/focus-sessions/", json={"task_id": task.id},
                              headers=headers_a).json()  # fmt: skip
        clock(minutes)
        client.post(f"{API}/focus-sessions/{session['id']}/finish", headers=headers_a)
    body = client.get(f"{API}/focus-sessions/stats?period=week", headers=headers_a).json()
    assert body["total_minutes"] == 40 and body["sessions"] == 2
    assert body["by_task"] == [{"task_id": task.id, "title": "Курсовая, глава 2", "minutes": 40}]
    active = client.get(f"{API}/focus-sessions/?status=active", headers=headers_a).json()
    assert active == []


def test_other_users_task_is_400(client, db, user_b, headers_a):
    task_b = make_task(db, user_b, make_plan(db, user_b, 2026, 5))
    body = {"task_id": task_b.id}
    assert client.post(f"{API}/focus-sessions/", json=body, headers=headers_a).status_code == 400
