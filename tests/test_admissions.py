"""Universities (§3.10, §5.9): applications, own checklists, copying, submission, time zones."""

from datetime import UTC, datetime

API = "/api/v1/applications/"


def make_app(client, headers, **extra):
    body = {"university": "Университет А", "deadline_date": "2027-01-15", **extra}
    response = client.post(API, json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def add_doc(client, headers, app_id, title):
    response = client.post(f"{API}{app_id}/documents/", json={"title": title}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_card_counts_and_default_timezone(client, headers_a):
    app = make_app(client, headers_a, program="Computer Science")
    assert (app["ready_count"], app["total"], app["submitted_at"]) == (0, 0, None)
    assert app["timezone"] == "Asia/Dushanbe"  # the site's TIME_ZONE
    assert app["deadline_time"] is None and app["deadline_at"] is None  # no invented time
    for title in ("Выписка оценок", "Сертификат языка", "Эссе", "Рекомендация"):
        add_doc(client, headers_a, app["id"], title)
    docs = client.get(f"{API}{app['id']}/documents/", headers=headers_a).json()
    for doc in docs[:2]:
        url = f"{API}{app['id']}/documents/{doc['id']}"
        client.patch(url, json={"ready": True}, headers=headers_a)
    card = client.get(f"{API}{app['id']}", headers=headers_a).json()
    assert (card["ready_count"], card["total"]) == (2, 4)


def test_copy_keeps_source_and_copies_only_titles_and_order(client, headers_a):
    """§7 test 20: copy, change a mark — the first application does not change."""
    first = make_app(client, headers_a, program="CS")
    second = make_app(client, headers_a, program="Math", deadline_date="2027-02-01")
    for title in ("Эссе", "Выписка", "Рекомендация"):
        add_doc(client, headers_a, first["id"], title)
    first_docs = client.get(f"{API}{first['id']}/documents/", headers=headers_a).json()
    client.patch(f"{API}{first['id']}/documents/{first_docs[0]['id']}", json={"ready": True},
                 headers=headers_a)  # fmt: skip
    copied = client.post(f"{API}{second['id']}/documents/copy",
                         json={"from_application_id": first["id"]}, headers=headers_a)  # fmt: skip
    assert copied.status_code == 201
    copy = copied.json()
    assert [d["title"] for d in copy] == ["Эссе", "Выписка", "Рекомендация"]
    assert not any(d["ready"] for d in copy)  # marks are not copied
    client.patch(f"{API}{second['id']}/documents/{copy[1]['id']}", json={"ready": True},
                 headers=headers_a)  # fmt: skip
    again = client.get(f"{API}{first['id']}/documents/", headers=headers_a).json()
    assert [(d["title"], d["ready"]) for d in again] == [
        ("Эссе", True), ("Выписка", False), ("Рекомендация", False)]  # fmt: skip


def test_all_ready_is_not_submitted_and_submission_can_be_undone(client, headers_a):
    app = make_app(client, headers_a)
    doc = add_doc(client, headers_a, app["id"], "Эссе")
    client.patch(f"{API}{app['id']}/documents/{doc['id']}", json={"ready": True}, headers=headers_a)
    card = client.get(f"{API}{app['id']}", headers=headers_a).json()
    assert card["ready_count"] == card["total"] == 1 and card["submitted_at"] is None
    submitted = client.patch(f"{API}{app['id']}", json={"submitted": True}, headers=headers_a)
    stamp = submitted.json()["submitted_at"]
    assert stamp is not None
    # a second «Заявка подана» keeps the first time
    again = client.patch(f"{API}{app['id']}", json={"submitted": True}, headers=headers_a)
    assert again.json()["submitted_at"] == stamp
    submitted_list = client.get(API, params={"submitted": True}, headers=headers_a).json()
    assert submitted_list[0]["id"] == app["id"]
    assert client.get(API, params={"submitted": False}, headers=headers_a).json() == []
    undone = client.patch(f"{API}{app['id']}", json={"submitted": False}, headers=headers_a)
    assert undone.json()["submitted_at"] is None


def test_deadline_crosses_the_date_between_zones(client, headers_a):
    """§7 test 20: 23:30 on 15 January in Los Angeles is already 16 January in UTC and Dushanbe."""
    app = make_app(client, headers_a, deadline_time="23:30", timezone="America/Los_Angeles")
    exact = datetime.fromisoformat(app["deadline_at"])
    assert exact.astimezone(UTC) == datetime(2027, 1, 16, 7, 30, tzinfo=UTC)
    assert app["deadline_date"] == "2027-01-15" and app["deadline_time"] == "23:30:00"


def test_nearest_open_first_and_submitted_last(client, headers_a):
    late = make_app(client, headers_a, university="Поздний", deadline_date="2027-03-01")
    early = make_app(client, headers_a, university="Ранний", deadline_date="2027-01-10")
    done = make_app(client, headers_a, university="Подан", deadline_date="2027-01-01")
    client.patch(f"{API}{done['id']}", json={"submitted": True}, headers=headers_a)
    order = [a["id"] for a in client.get(API, headers=headers_a).json()]
    assert order == [early["id"], late["id"], done["id"]]


def test_two_programs_of_one_university_are_two_cards(client, headers_a):
    make_app(client, headers_a, program="CS")
    make_app(client, headers_a, program="CS", round="Regular", deadline_date="2027-03-01")
    assert len(client.get(API, headers=headers_a).json()) == 2


def test_checklist_rename_reorder_delete(client, headers_a):
    app = make_app(client, headers_a)
    a, b, c = (add_doc(client, headers_a, app["id"], t) for t in ("A", "B", "C"))
    url = f"{API}{app['id']}/documents/"
    client.patch(f"{url}{c['id']}", json={"position": 0, "title": "C2"}, headers=headers_a)
    assert [d["title"] for d in client.get(url, headers=headers_a).json()] == ["C2", "A", "B"]
    assert client.delete(f"{url}{a['id']}", headers=headers_a).status_code == 204
    docs = client.get(url, headers=headers_a).json()
    assert [(d["title"], d["position"]) for d in docs] == [("C2", 0), ("B", 1)]


def test_passed_deadline_keeps_data(client, headers_a):
    app = make_app(client, headers_a, deadline_date="2020-01-01")
    add_doc(client, headers_a, app["id"], "Эссе")
    card = client.get(f"{API}{app['id']}", headers=headers_a).json()
    assert card["is_overdue"] is True and card["total"] == 1


def test_unknown_timezone_is_rejected(client, headers_a):
    body = {"university": "U", "deadline_date": "2027-01-15", "timezone": "Mars/Base"}
    assert client.post(API, json=body, headers=headers_a).status_code == 422


def test_other_users_applications_and_documents(client, headers_a, headers_b):
    """§7 tests 1 and 5: someone else's application is 404, also as a parent and a copy source."""
    mine = make_app(client, headers_a)
    theirs = make_app(client, headers_b)
    doc = add_doc(client, headers_b, theirs["id"], "Чужое")
    tid = theirs["id"]
    assert [a["id"] for a in client.get(API, headers=headers_a).json()] == [mine["id"]]
    for method, url, kwargs in [
        ("get", f"{API}{theirs['id']}", {}),
        ("patch", f"{API}{theirs['id']}", {"json": {"submitted": True}}),
        ("delete", f"{API}{theirs['id']}", {}),
        ("get", f"{API}{theirs['id']}/documents/", {}),
        ("post", f"{API}{theirs['id']}/documents/", {"json": {"title": "X"}}),
        ("patch", f"{API}{theirs['id']}/documents/{doc['id']}", {"json": {"ready": True}}),
        ("delete", f"{API}{theirs['id']}/documents/{doc['id']}", {}),
        ("patch", f"{API}{mine['id']}/documents/{doc['id']}", {"json": {"ready": True}}),
        ("post", f"{API}{mine['id']}/documents/copy", {"json": {"from_application_id": tid}}),
        ("post", f"{API}{tid}/documents/copy", {"json": {"from_application_id": mine["id"]}}),
    ]:  # fmt: skip
        response = getattr(client, method)(url, headers=headers_a, **kwargs)
        assert response.status_code == 404, (method, url)
    their_docs = client.get(f"{API}{tid}/documents/", headers=headers_b).json()
    assert their_docs[0]["ready"] is False
