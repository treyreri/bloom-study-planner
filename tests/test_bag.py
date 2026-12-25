"""What to bring (§3.14, §7 test 25): items merged by title, marks per date, one-off items."""

from datetime import date, time

from app.models.study import ScheduleSlot
from tests.factories import make_subject

API = "/api/v1/"
MONDAY = date(2027, 1, 18)  # weekday 0
NEXT_MONDAY = date(2027, 1, 25)


def slot(db, user, subject, weekday=0, start=time(9, 0), end=time(10, 30)):
    row = ScheduleSlot(user_id=user.id, subject_id=subject.id, weekday=weekday, start_time=start,
                       end_time=end)  # fmt: skip
    db.add(row)
    db.commit()
    return row


def add_item(client, headers, subject_id, title):
    response = client.post(f"{API}subjects/{subject_id}/items/", json={"title": title},
                           headers=headers)  # fmt: skip
    assert response.status_code == 201, response.text
    return response.json()


def bag(client, headers, day):
    return client.get(f"{API}bag/{day.isoformat()}", headers=headers).json()


def test_two_classes_with_a_laptop_give_one_item(client, db, user_a, headers_a):
    python, sql = make_subject(db, user_a, "Python"), make_subject(db, user_a, "SQL")
    slot(db, user_a, python)
    slot(db, user_a, sql, start=time(11, 0), end=time(12, 30))
    add_item(client, headers_a, python.id, "Ноутбук")
    add_item(client, headers_a, sql.id, "  ноутбук ")
    add_item(client, headers_a, sql.id, "Тетрадь")
    body = bag(client, headers_a, MONDAY)
    assert body["has_classes"] is True
    laptop = [i for i in body["items"] if i["key"] == "ноутбук"]
    assert len(laptop) == 1 and laptop[0]["title"] == "Ноутбук"
    assert {s["name"] for s in laptop[0]["subjects"]} == {"Python", "SQL"}
    assert {i["title"] for i in body["items"]} == {"Ноутбук", "Тетрадь"}


def test_a_mark_stays_on_its_date(client, db, user_a, headers_a):
    python = make_subject(db, user_a, "Python")
    slot(db, user_a, python)
    add_item(client, headers_a, python.id, "Ноутбук")
    response = client.patch(f"{API}bag/{MONDAY}", json={"title": " НОУТБУК ", "packed": True},
                            headers=headers_a)  # fmt: skip
    assert response.status_code == 200
    assert response.json()["items"][0]["packed"] is True
    assert bag(client, headers_a, NEXT_MONDAY)["items"][0]["packed"] is False


def test_extra_item_survives_removing_the_class(client, db, user_a, headers_a):
    python = make_subject(db, user_a, "Python")
    lesson = slot(db, user_a, python)
    add_item(client, headers_a, python.id, "Ноутбук")
    client.patch(f"{API}bag/{MONDAY}", json={"title": "Ноутбук", "packed": True}, headers=headers_a)
    client.patch(f"{API}bag/{MONDAY}", json={"title": "Распечатанное эссе", "extra": "add"},
                 headers=headers_a)  # fmt: skip
    assert client.delete(f"{API}schedule/{lesson.id}", headers=headers_a).status_code == 204
    body = bag(client, headers_a, MONDAY)
    assert body["has_classes"] is False  # «Пар нет»
    assert [(i["title"], i["is_extra"]) for i in body["items"]] == [("Распечатанное эссе", True)]
    # the class comes back: the remaining mark is kept
    slot(db, user_a, python)
    items = {i["title"]: i for i in bag(client, headers_a, MONDAY)["items"]}
    assert items["Ноутбук"]["packed"] is True and "Распечатанное эссе" in items


def test_only_marks_and_extras_change(client, db, user_a, headers_a):
    python = make_subject(db, user_a, "Python")
    slot(db, user_a, python)
    add_item(client, headers_a, python.id, "Ноутбук")
    url = f"{API}bag/{MONDAY}"

    def change(**body):
        return client.patch(url, json=body, headers=headers_a).status_code

    assert change(title="Зонт", packed=True) == 404
    assert change(title="Ноутбук", extra="add") == 409
    assert change(title="Ноутбук", extra="remove") == 404
    assert change(title="Ноутбук") == 400
    change(title="Эссе", extra="add")
    assert change(title="эссе", extra="remove") == 200
    assert [i["title"] for i in bag(client, headers_a, MONDAY)["items"]] == ["Ноутбук"]


def test_sunday_has_no_classes(client, headers_a):
    body = bag(client, headers_a, date(2027, 1, 24))
    assert body == {"date": "2027-01-24", "has_classes": False, "items": []}


def test_other_users_subject_items_and_bag(client, db, user_a, user_b, headers_a, headers_b):
    theirs = make_subject(db, user_b, "Их предмет")
    item = add_item(client, headers_b, theirs.id, "Их вещь")
    slot(db, user_b, theirs)
    assert client.get(f"{API}subjects/{theirs.id}/items/", headers=headers_a).status_code == 404
    assert client.post(f"{API}subjects/{theirs.id}/items/", json={"title": "X"},
                       headers=headers_a).status_code == 404  # fmt: skip
    assert client.delete(f"{API}subjects/{theirs.id}/items/{item['id']}",
                         headers=headers_a).status_code == 404  # fmt: skip
    mine = make_subject(db, user_a, "Мой")
    assert client.delete(f"{API}subjects/{mine.id}/items/{item['id']}",
                         headers=headers_a).status_code == 404  # fmt: skip
    assert bag(client, headers_a, MONDAY) == {"date": MONDAY.isoformat(), "has_classes": False,
                                               "items": []}  # fmt: skip
