"""Wishlist (§3.21)."""

from tests.test_auth import PNG_1PX

URL = "/api/v1/wishlist/"


def wish(client, headers, **fields):
    response = client.post(URL, json={"title": "Желание", **fields}, headers=headers)
    assert response.status_code == 201
    return response.json()


def test_create_defaults(client, headers_a):
    item = wish(client, headers_a)
    assert item["category"] == "wish" and item["status"] == "active"
    assert item["done_at"] is None and item["image_url"] is None


def test_mark_done_with_date_and_undo(client, headers_a):
    item = wish(client, headers_a)
    done = client.post(f"{URL}{item['id']}/done", json={"done_at": "2026-12-20"}, headers=headers_a)
    assert done.json()["status"] == "done" and done.json()["done_at"] == "2026-12-20"
    undone = client.patch(f"{URL}{item['id']}", json={"status": "active"}, headers=headers_a)
    assert undone.json()["done_at"] is None


def test_mark_done_without_body_uses_today(client, headers_a):
    item = wish(client, headers_a)
    assert client.post(f"{URL}{item['id']}/done", headers=headers_a).json()["done_at"]


def test_filter_by_category_and_status(client, headers_a):
    a = wish(client, headers_a, title="Книга", category="book")
    wish(client, headers_a, title="Поездка", category="place")
    client.post(f"{URL}{a['id']}/done", headers=headers_a)
    titles = lambda q: [w["title"] for w in client.get(f"{URL}?{q}", headers=headers_a).json()]  # noqa: E731
    assert titles("category=book") == ["Книга"]
    assert titles("status=active") == ["Поездка"]
    assert titles("status=done&category=book") == ["Книга"]


def test_bad_category_is_422(client, headers_a):
    response = client.post(URL, json={"title": "x", "category": "car"}, headers=headers_a)
    assert response.status_code == 422


def test_image_upload(client, headers_a):
    item = wish(client, headers_a)
    files = {"image": ("w.png", PNG_1PX, "image/png")}
    response = client.post(f"{URL}{item['id']}/image", files=files, headers=headers_a)
    assert response.status_code == 200
    assert response.json()["image_url"].startswith("/media/wishlist/")
