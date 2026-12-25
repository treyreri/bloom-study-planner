"""Writing (§3.13, §7 test 23): prompts without repeats, own prompts, prompt copies, two tabs."""

from app.models.writing import Prompt

API = "/api/v1/"


def post(client, headers, path, body, code=201):
    response = client.post(f"{API}{path}", json=body, headers=headers)
    assert response.status_code == code, response.text
    return response.json()


def shared_prompts(db, locale="en", genre="choice", count=5):
    rows = [Prompt(owner_id=None, locale=locale, genre=genre, question=f"{locale} {genre} {i}?")
            for i in range(count)]  # fmt: skip
    db.add_all(rows)
    db.commit()
    return rows


def language(client, headers, name="English", locale="en"):
    return post(client, headers, "languages/", {"name": name, "locale": locale})


def test_set_is_used_up_without_repeats_then_reshuffled(client, db, headers_a):
    shared_prompts(db)
    shared_prompts(db, genre="mystery", count=2)
    lang = language(client, headers_a, locale="en-US")
    draw = {"language_id": lang["id"], "genre": "choice"}
    first = [post(client, headers_a, "prompts/draw", draw, 200)["question"] for _ in range(5)]
    assert len(set(first)) == 5 and all(q.startswith("en choice") for q in first)
    second = [post(client, headers_a, "prompts/draw", draw, 200)["question"] for _ in range(5)]
    assert second[0] != first[-1]  # no immediate repeat after the reshuffle
    assert len(set(second)) == 5
    any_genre = {post(client, headers_a, "prompts/draw", {"language_id": lang["id"]}, 200)["genre"]
                 for _ in range(3)}  # fmt: skip
    assert "mystery" in any_genre  # the two unseen mystery prompts come first


def test_single_prompt_set_and_language_without_prompts(client, db, headers_a):
    shared_prompts(db, count=1)
    lang = language(client, headers_a)
    draw = {"language_id": lang["id"], "genre": "choice"}
    assert post(client, headers_a, "prompts/draw", draw, 200)["question"] == "en choice 0?"
    assert post(client, headers_a, "prompts/draw", draw, 200)["question"] == "en choice 0?"
    arabic = language(client, headers_a, "Арабский", "ar")
    empty = post(client, headers_a, "prompts/draw", {"language_id": arabic["id"]}, 404)
    assert "Моя тема" in empty["detail"]


def test_own_prompts_are_drawn_and_only_own_are_editable(client, db, headers_a, headers_b):
    [shared] = shared_prompts(db, locale="ar", count=1)
    arabic = language(client, headers_a, "Арабский", "ar")
    mine = post(client, headers_a, "prompts/", {"locale": "AR", "genre": "letter",
                                                "question": "رسالة إلى نفسي؟"})  # fmt: skip
    assert mine["own"] is True and mine["locale"] == "ar"
    drawn = post(client, headers_a, "prompts/draw", {"language_id": arabic["id"],
                                                     "genre": "letter"}, 200)  # fmt: skip
    assert drawn["question"] == "رسالة إلى نفسي؟"
    assert client.patch(f"{API}prompts/{shared.id}", json={"question": "x"},
                        headers=headers_a).status_code == 403  # fmt: skip
    assert client.patch(f"{API}prompts/{mine['id']}", json={"question": "x"},
                        headers=headers_b).status_code == 404  # fmt: skip
    assert client.delete(f"{API}prompts/{mine['id']}", headers=headers_b).status_code == 404
    listed = client.get(f"{API}prompts/", params={"locale": "ar"}, headers=headers_b).json()
    assert [p["id"] for p in listed] == [shared.id]
    post(client, headers_b, "prompts/draw", {"language_id": arabic["id"]}, 400)


def test_prompt_is_copied_into_the_entry(client, db, headers_a):
    [prompt] = shared_prompts(db, count=1)
    lang = language(client, headers_a)
    drawn = post(client, headers_a, "prompts/draw", {"language_id": lang["id"]}, 200)
    entry = post(client, headers_a, "writing/", {"language_id": lang["id"], "title": "Draft",
                                                 "prompt_snapshot": drawn["question"],
                                                 "body": "I would"})  # fmt: skip
    prompt.question = "A new wording?"
    db.commit()
    again = client.get(f"{API}writing/{entry['id']}", headers=headers_a).json()
    assert again["prompt_snapshot"] == "en choice 0?" and again["revision"] == 1


def test_two_tabs_conflict_keeps_the_first_save(client, headers_a, headers_b):
    lang = language(client, headers_a, "Корейский", "ko")
    entry = post(client, headers_a, "writing/", {"language_id": lang["id"], "title": "나의 꿈"})
    url = f"{API}writing/{entry['id']}"
    tab1 = client.patch(url, json={"revision": 1, "body": "첫 번째 탭"}, headers=headers_a)
    assert tab1.status_code == 200 and tab1.json()["revision"] == 2
    tab2 = client.patch(url, json={"revision": 1, "body": "두 번째 탭"}, headers=headers_a)
    assert tab2.status_code == 409 and "Скопируйте" in tab2.json()["detail"]
    current = client.get(url, headers=headers_a).json()
    assert current["body"] == "첫 번째 탭" and current["revision"] == 2
    # the other tab reloads, then saves over the new revision
    done = client.patch(url, json={"revision": 2, "body": "두 번째 탭", "status": "done"},
                        headers=headers_a).json()  # fmt: skip
    assert done["status"] == "done" and done["revision"] == 3
    assert client.get(url, headers=headers_b).status_code == 404
    assert client.patch(url, json={"revision": 3}, headers=headers_b).status_code == 404


def test_archive_filters_by_language_and_status(client, headers_a):
    ko = language(client, headers_a, "Корейский", "ko")
    fr = language(client, headers_a, "Français", "fr")
    post(client, headers_a, "writing/", {"language_id": ko["id"], "title": "A"})
    post(client, headers_a, "writing/", {"language_id": ko["id"], "title": "B", "status": "done"})
    post(client, headers_a, "writing/", {"language_id": fr["id"], "title": "C"})
    titles = lambda **p: {e["title"] for e in client.get(f"{API}writing/", params=p,  # noqa: E731
                                                         headers=headers_a).json()}  # fmt: skip
    assert titles(language_id=ko["id"]) == {"A", "B"}
    assert titles(language_id=ko["id"], status="done") == {"B"}
    assert titles(status="draft") == {"A", "C"}
