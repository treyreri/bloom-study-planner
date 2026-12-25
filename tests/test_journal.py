"""Memory Garden (§3.16), «В этот день» (§3.17): spec §7 tests 6, 14, 15."""

from datetime import date
from unittest.mock import patch

import pytest

from tests.test_auth import PNG_1PX

URL = "/api/v1/journal/"
TODAY = date(2026, 12, 25)


def create(client, headers, **fields):
    body = {"title": "Запись", **fields}
    response = client.post(URL, json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_entry_with_tags_and_default_date(client, headers_a):
    entry = create(client, headers_a, text="Текст", mood=4, tags=["Зима", "#друзья", "зима", " "])
    assert entry["tags"] == ["друзья", "Зима"]  # duplicates removed, sorted by name
    assert entry["mood"] == 4
    assert entry["photos"] == []
    assert date.fromisoformat(entry["date"])


def test_tags_are_reused_and_listed(client, headers_a):
    create(client, headers_a, tags=["учёба"])
    create(client, headers_a, tags=["Учёба", "лето"])
    names = [t["name"] for t in client.get("/api/v1/tags/", headers=headers_a).json()]
    assert names == ["лето", "учёба"]


def test_update_entry_replaces_tags_and_clears_mood(client, headers_a):
    entry = create(client, headers_a, mood=3, tags=["a", "b"])
    response = client.patch(f"{URL}{entry['id']}", json={"tags": ["c"], "mood": None},
                            headers=headers_a)  # fmt: skip
    assert response.json()["tags"] == ["c"] and response.json()["mood"] is None


@pytest.mark.parametrize(
    ("query", "expected"),
    [("search=снег", {"Первый снег"}), ("search=лекции", {"Конспект"}),
     ("search=друзья", {"Кафе"}), ("tag=друзья", {"Кафе"}), ("search=нет такого", set())],
)  # fmt: skip
def test_search_by_title_text_and_tag(client, headers_a, query, expected):
    """Spec §7 test 15."""
    create(client, headers_a, title="Первый снег", text="Шли домой")
    create(client, headers_a, title="Конспект", text="После лекции")
    create(client, headers_a, title="Кафе", text="Вечер", tags=["Друзья"])
    titles = {e["title"] for e in client.get(f"{URL}?{query}", headers=headers_a).json()}
    assert titles == expected


def test_filters_by_year_month_mood(client, headers_a):
    create(client, headers_a, title="A", date="2025-03-10", mood=5)
    create(client, headers_a, title="B", date="2025-04-10", mood=2)
    create(client, headers_a, title="C", date="2026-03-10", mood=5)
    get = lambda q: [e["title"] for e in client.get(f"{URL}?{q}", headers=headers_a).json()]  # noqa: E731
    assert get("year=2025") == ["B", "A"]
    assert get("year=2025&month=3") == ["A"]
    assert get("mood=5") == ["C", "A"]


def test_archive_counts_by_year_and_month(client, headers_a):
    for day in ("2025-03-01", "2025-03-20", "2026-01-05"):
        create(client, headers_a, date=day)
    archive = client.get(f"{URL}archive", headers=headers_a).json()
    assert archive == [
        {"year": 2026, "month": 1, "count": 1},
        {"year": 2025, "month": 3, "count": 2},
    ]


def test_on_this_day_only_same_day_earlier_years(client, headers_a):
    """Spec §7 test 14."""
    create(client, headers_a, title="год назад", date="2025-12-25")
    create(client, headers_a, title="два года назад", date="2024-12-25")
    create(client, headers_a, title="сегодня", date="2026-12-25")
    create(client, headers_a, title="другой день", date="2025-12-24")
    create(client, headers_a, title="другой месяц", date="2025-11-25")
    with patch("app.services.journal.local_today", return_value=TODAY):
        titles = [e["title"] for e in client.get(f"{URL}on-this-day", headers=headers_a).json()]
    assert titles == ["год назад", "два года назад"]


def test_dashboard_shows_on_this_day_only_when_present(client, headers_a):
    with patch("app.services.journal.local_today", return_value=TODAY):
        assert client.get("/api/v1/dashboard", headers=headers_a).json()["on_this_day"] == []
        create(client, headers_a, title="год назад", date="2025-12-25")
        data = client.get("/api/v1/dashboard", headers=headers_a).json()
    assert [e["title"] for e in data["on_this_day"]] == ["год назад"]


def test_related_by_tag_or_month(client, headers_a):
    base = create(client, headers_a, title="База", date="2026-05-01", tags=["море"])
    create(client, headers_a, title="Тот же тег", date="2025-08-01", tags=["море"])
    create(client, headers_a, title="Тот же месяц", date="2024-05-20")
    create(client, headers_a, title="Чужое", date="2026-07-01", tags=["горы"])
    titles = {
        e["title"] for e in client.get(f"{URL}{base['id']}/related", headers=headers_a).json()
    }
    assert titles == {"Тот же тег", "Тот же месяц"}


def test_photo_upload_and_delete(client, headers_a):
    entry = create(client, headers_a)
    files = {"photo": ("p.png", PNG_1PX, "image/png")}
    photo = client.post(f"{URL}{entry['id']}/photos", files=files, headers=headers_a)
    assert photo.status_code == 201
    assert photo.json()["url"].startswith("/media/journal/")
    full = client.get(f"{URL}{entry['id']}", headers=headers_a).json()
    assert len(full["photos"]) == 1
    deleted = client.delete(f"{URL}{entry['id']}/photos/{photo.json()['id']}", headers=headers_a)
    assert deleted.status_code == 204
    assert client.get(f"{URL}{entry['id']}", headers=headers_a).json()["photos"] == []


@pytest.mark.parametrize(
    "content",
    [b"GIF89a fake", b"%PDF-1.4", PNG_1PX + b"\0" * (5 * 1024 * 1024)],
    ids=["gif", "pdf", "too-big"],
)
def test_bad_photo_is_rejected(client, headers_a, content):
    """Spec §7 test 6."""
    entry = create(client, headers_a)
    files = {"photo": ("p.png", content, "image/png")}
    response = client.post(f"{URL}{entry['id']}/photos", files=files, headers=headers_a)
    assert response.status_code == 400


def test_photo_of_another_entry_is_404(client, headers_a):
    one = create(client, headers_a)
    two = create(client, headers_a)
    files = {"photo": ("p.png", PNG_1PX, "image/png")}
    photo = client.post(f"{URL}{one['id']}/photos", files=files, headers=headers_a).json()
    response = client.delete(f"{URL}{two['id']}/photos/{photo['id']}", headers=headers_a)
    assert response.status_code == 404


def test_duplicate_tag_is_409(client, headers_a):
    client.post("/api/v1/tags/", json={"name": "Учёба"}, headers=headers_a)
    response = client.post("/api/v1/tags/", json={"name": "учёба"}, headers=headers_a)
    assert response.status_code == 409


def test_deleting_tag_keeps_entries(client, headers_a):
    entry = create(client, headers_a, tags=["лишний"])
    tag_id = client.get("/api/v1/tags/", headers=headers_a).json()[0]["id"]
    assert client.delete(f"/api/v1/tags/{tag_id}", headers=headers_a).status_code == 204
    assert client.get(f"{URL}{entry['id']}", headers=headers_a).json()["tags"] == []
