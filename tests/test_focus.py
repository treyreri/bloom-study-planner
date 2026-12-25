"""Study timer sessions and statistics (spec §3.7, §5.5)."""

from datetime import UTC, date, datetime

from app.models.focus import PomodoroSession
from app.services import stats
from tests.factories import make_subject

URL = "/api/v1/pomodoro/"


def add_session(db, user, started_at, minutes, subject=None):
    db.add(PomodoroSession(user_id=user.id, started_at=started_at, duration_min=minutes,
                           subject_id=subject.id if subject else None))  # fmt: skip
    db.commit()


def test_create_session(client, db, user_a, headers_a):
    subject = make_subject(db, user_a)
    response = client.post(URL, json={"subject_id": subject.id, "duration_min": 25},
                           headers=headers_a)  # fmt: skip
    assert response.status_code == 201
    body = response.json()
    assert body["subject"]["name"] == "SQL"
    assert client.get(URL, headers=headers_a).json()[0]["id"] == body["id"]


def test_delete_session_owner_only(client, headers_a, headers_b):
    session_id = client.post(URL, json={"duration_min": 25}, headers=headers_a).json()["id"]
    assert client.delete(f"{URL}{session_id}", headers=headers_b).status_code == 404
    assert client.delete(f"{URL}{session_id}", headers=headers_a).status_code == 204
    assert client.get(URL, headers=headers_a).json() == []


def test_foreign_subject_and_bad_duration(client, db, user_b, headers_a):
    foreign = make_subject(db, user_b)
    payload = {"subject_id": foreign.id, "duration_min": 25}
    assert client.post(URL, json=payload, headers=headers_a).status_code == 400
    assert client.post(URL, json={"duration_min": 0}, headers=headers_a).status_code == 422


def test_stats_by_subject_and_day(db, user_a, user_b):
    sql, eng = make_subject(db, user_a, "SQL"), make_subject(db, user_a, "Английский")
    add_session(db, user_a, datetime(2026, 12, 21, 6, 0, tzinfo=UTC), 25, sql)
    add_session(db, user_a, datetime(2026, 12, 21, 7, 0, tzinfo=UTC), 25, sql)
    add_session(db, user_a, datetime(2026, 12, 23, 6, 0, tzinfo=UTC), 30, eng)
    add_session(db, user_a, datetime(2026, 12, 23, 9, 0, tzinfo=UTC), 15)
    add_session(db, user_a, datetime(2026, 12, 14, 6, 0, tzinfo=UTC), 99, sql)  # last week
    add_session(db, user_b, datetime(2026, 12, 22, 6, 0, tzinfo=UTC), 50)  # other user

    body = stats.pomodoro_stats(db, user_a, "week", today=date(2026, 12, 25))
    assert (body["start"], body["end"]) == (date(2026, 12, 21), date(2026, 12, 27))
    assert (body["total_minutes"], body["sessions"]) == (95, 4)
    assert [(s["name"], s["minutes"]) for s in body["by_subject"]] == [
        ("SQL", 50), ("Английский", 30), ("Без предмета", 15)]  # fmt: skip
    assert body["by_day"] == [{"date": date(2026, 12, 21), "minutes": 50},
                              {"date": date(2026, 12, 23), "minutes": 45}]  # fmt: skip


def test_day_is_counted_in_time_zone(db, user_a):
    # 20:00 UTC on Dec 21 is already Dec 22 in Asia/Dushanbe (UTC+5)
    add_session(db, user_a, datetime(2026, 12, 21, 20, 0, tzinfo=UTC), 25)
    body = stats.pomodoro_stats(db, user_a, "week", today=date(2026, 12, 25))
    assert body["by_day"] == [{"date": date(2026, 12, 22), "minutes": 25}]


def test_stats_endpoint_validates_period(client, headers_a):
    assert (
        client.get(f"{URL}stats", params={"period": "month"}, headers=headers_a).status_code == 200
    )
    assert (
        client.get(f"{URL}stats", params={"period": "year"}, headers=headers_a).status_code == 422
    )
