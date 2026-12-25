"""Brain Dump (§3.20), spec §7 test 12 (goal conversion arrives with goals in stage 8)."""

import pytest

URL = "/api/v1/braindump/"


def note(client, headers, text="Прочитать главу про индексы"):
    response = client.post(URL, json={"text": text}, headers=headers)
    assert response.status_code == 201
    return response.json()


def test_create_list_delete(client, headers_a):
    item = note(client, headers_a)
    assert item["is_processed"] is False and item["converted_type"] is None
    assert [i["id"] for i in client.get(URL, headers=headers_a).json()] == [item["id"]]
    assert client.delete(f"{URL}{item['id']}", headers=headers_a).status_code == 204
    assert client.get(URL, headers=headers_a).json() == []


@pytest.mark.parametrize(
    ("body", "check_url", "field", "value"),
    [
        ({"type": "task", "date": "2026-12-28", "priority": "high"}, "/api/v1/tasks/{id}",
         "priority", "high"),
        ({"type": "idea"}, "/api/v1/wishlist/{id}", "category", "idea"),
        ({"type": "journal"}, "/api/v1/journal/{id}", "title", "Прочитать главу про индексы"),
    ],
)  # fmt: skip
def test_convert_creates_object_and_marks_processed(
    client, headers_a, body, check_url, field, value
):
    item = note(client, headers_a)
    response = client.post(f"{URL}{item['id']}/convert", json=body, headers=headers_a)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["item"]["is_processed"] is True
    assert data["item"]["converted_type"] == body["type"]
    assert data["item"]["converted_id"] == data["id"]
    created = client.get(check_url.format(id=data["id"]), headers=headers_a)
    assert created.status_code == 200
    assert created.json()[field] == value


def test_task_conversion_needs_date(client, headers_a):
    item = note(client, headers_a)
    response = client.post(f"{URL}{item['id']}/convert", json={"type": "task"}, headers=headers_a)
    assert response.status_code == 422


def test_second_conversion_is_rejected(client, headers_a):
    item = note(client, headers_a)
    client.post(f"{URL}{item['id']}/convert", json={"type": "idea"}, headers=headers_a)
    response = client.post(f"{URL}{item['id']}/convert", json={"type": "idea"}, headers=headers_a)
    assert response.status_code == 400


def test_custom_title_keeps_text_as_description(client, headers_a):
    item = note(client, headers_a, "Длинная мысль про то, что почитать летом")
    data = client.post(f"{URL}{item['id']}/convert", json={"type": "idea", "title": "Книги на лето",
                       "category": "book"}, headers=headers_a).json()  # fmt: skip
    wish = client.get(f"/api/v1/wishlist/{data['id']}", headers=headers_a).json()
    assert wish["title"] == "Книги на лето" and wish["category"] == "book"
    assert wish["description"].startswith("Длинная мысль")
