"""Future Me (§3.18, §5.9, §7 test 24): sealed until midnight in the letter's own zone."""

from datetime import UTC, datetime

import pytest

from app.core.config import settings
from app.services import letters as letters_service
from tests.conftest import PASSWORD

API = "/api/v1/letters/"
SECRET = "Секретный текст для будущей меня"
# 17.06.2027 00:00 in Asia/Dushanbe (UTC+5) is 16.06.2027 19:00 UTC
BEFORE = datetime(2027, 6, 16, 18, 59, 59, tzinfo=UTC)
MIDNIGHT = datetime(2027, 6, 16, 19, 0, 0, tzinfo=UTC)
WRITING_DAY = datetime(2026, 12, 25, 9, 0, tzinfo=UTC)


@pytest.fixture
def clock(monkeypatch):
    """Server time used by the letters service."""
    now = {"value": WRITING_DAY}
    monkeypatch.setattr(letters_service, "utc_now", lambda: now["value"])
    return now


def draft(client, headers, **extra):
    body = {"envelope_title": "Первое лето после школы", "body": SECRET,
            "open_date": "2027-06-17", "timezone": "Asia/Dushanbe", **extra}  # fmt: skip
    response = client.post(API, json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_draft_can_be_reread_and_changed(client, headers_a, clock):
    letter = draft(client, headers_a)
    assert letter["status"] == "draft" and letter["body"] == SECRET
    changed = client.patch(f"{API}{letter['id']}", json={"body": "Новый текст"}, headers=headers_a)
    assert changed.json()["body"] == "Новый текст"
    assert changed.headers["cache-control"] == "no-store"
    assert client.get(f"{API}{letter['id']}", headers=headers_a).json()["body"] == "Новый текст"


def test_sealed_letter_opens_at_midnight_in_its_zone(client, headers_a, clock, monkeypatch):
    letter = draft(client, headers_a)
    url = f"{API}{letter['id']}"
    sealed = client.post(f"{url}/seal", headers=headers_a)
    assert sealed.status_code == 200 and "body" not in sealed.json()
    assert sealed.json()["unlock_at"].startswith("2027-06-16T19:00:00")
    assert SECRET not in sealed.text

    # the list, a direct GET and the page never carry the text
    listed = client.get(API, headers=headers_a)
    assert listed.headers["cache-control"] == "no-store"
    assert SECRET not in listed.text and "body" not in listed.json()[0]
    direct = client.get(url, headers=headers_a)
    assert direct.json()["body"] is None and direct.json()["status"] == "sealed"
    assert SECRET not in direct.text

    # changing the date, the text or deleting is refused; the error does not echo the text
    for change in ({"open_date": "2027-01-01"}, {"timezone": "Pacific/Kiritimati"},
                   {"body": "x"}):  # fmt: skip
        refused = client.patch(url, json=change, headers=headers_a)
        assert refused.status_code == 403 and SECRET not in refused.text
    assert client.delete(url, headers=headers_a).status_code == 403
    assert client.post(f"{url}/seal", headers=headers_a).status_code == 409

    # 23:59:59 the day before: refused; another site or profile zone does not move it
    clock["value"] = BEFORE
    monkeypatch.setattr(settings, "TIME_ZONE", "Pacific/Kiritimati")  # UTC+14
    early = client.post(f"{url}/open", headers=headers_a)
    assert early.status_code == 403 and SECRET not in early.text
    assert client.get(API, headers=headers_a).json()[0]["status"] == "sealed"

    # 00:00 in Asia/Dushanbe: allowed, the first opening is recorded once
    clock["value"] = MIDNIGHT
    assert client.get(API, headers=headers_a).json()[0]["status"] == "ready"
    assert client.get(url, headers=headers_a).json()["body"] is None  # only by pressing «Открыть»
    opened = client.post(f"{url}/open", headers=headers_a)
    assert opened.status_code == 200 and opened.json()["body"] == SECRET
    assert opened.headers["cache-control"] == "no-store"
    first = opened.json()["opened_at"]
    clock["value"] = datetime(2027, 7, 1, tzinfo=UTC)
    again = client.post(f"{url}/open", headers=headers_a).json()
    assert again["opened_at"] == first
    # stays in the archive for rereading
    assert client.get(url, headers=headers_a).json()["body"] == SECRET


def test_someone_elses_letter_is_always_404(client, headers_a, headers_b, clock):
    letter = draft(client, headers_a)
    url = f"{API}{letter['id']}"
    for method, path in (("get", url), ("patch", url), ("delete", url),
                         ("post", f"{url}/seal"), ("post", f"{url}/open")):  # fmt: skip
        kwargs = {"json": {}} if method == "patch" else {}
        response = getattr(client, method)(path, headers=headers_b, **kwargs)
        assert response.status_code == 404 and SECRET not in response.text
    client.post(f"{url}/seal", headers=headers_a)
    clock["value"] = MIDNIGHT
    assert client.post(f"{url}/open", headers=headers_b).status_code == 404
    assert client.get(API, headers=headers_b).json() == []


def test_seal_needs_text_and_a_future_date(client, headers_a, clock):
    empty = draft(client, headers_a, body="  ")
    assert client.post(f"{API}{empty['id']}/seal", headers=headers_a).status_code == 400
    past = client.post(API, json={"envelope_title": "x", "body": "y", "open_date": "2026-12-25",
                                  "timezone": "Asia/Dushanbe"}, headers=headers_a)  # fmt: skip
    assert past.status_code == 400
    bad_zone = client.post(API, json={"envelope_title": "x", "body": SECRET,
                                      "open_date": "2027-06-17", "timezone": "Mars/Base"},
                           headers=headers_a)  # fmt: skip
    assert bad_zone.status_code == 422 and SECRET not in bad_zone.text
    assert client.post(f"{API}{empty['id']}/open", headers=headers_a).status_code == 409


def test_letters_page_has_no_text(client, user_a, headers_a, clock):
    letter = draft(client, headers_a)
    client.post(f"{API}{letter['id']}/seal", headers=headers_a)
    login = client.post("/api/v1/auth/login", data={"username": "alice", "password": PASSWORD})
    assert login.status_code == 200
    page = client.get("/letters/")
    assert page.status_code == 200 and SECRET not in page.text
