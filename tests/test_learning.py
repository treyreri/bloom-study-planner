"""Terms, dictionaries and practice (§3.11, §3.12, §7 tests 21–22), ownership through parents."""

API = "/api/v1/"


def post(client, headers, path, body, code=201):
    response = client.post(f"{API}{path}", json=body, headers=headers)
    assert response.status_code == code, response.text
    return response.json()


def make_topic(client, headers, title="Django", track="Backend"):
    track_id = post(client, headers, "tracks/", {"title": track})["id"]
    return post(client, headers, "topics/", {"track_id": track_id, "title": title})


def make_terms(client, headers, topic_id, count, prefix="Term"):
    return [
        post(client, headers, "terms/", {"topic_id": topic_id, "title": f"{prefix} {i}",
                                         "definition": f"Definition {i}"})["id"]
        for i in range(count)
    ]  # fmt: skip


def answer(client, headers, practice, result):
    return post(client, headers, f"practice/{practice['id']}/answer",
                {"card_id": practice["card"]["id"], "result": result}, 200)  # fmt: skip


# --- terms ------------------------------------------------------------------------------


def test_card_keeps_code_indentation_and_search_finds_text(client, headers_a):
    topic = make_topic(client, headers_a)
    code = "class M:\n    def __call__(self, request):\n        return self.get(request)\n"
    post(client, headers_a, "terms/", {
        "topic_id": topic["id"], "title": "Middleware", "definition": "Слой вокруг запроса",
        "code": code, "contrast": "Сигналы",
    })  # fmt: skip
    found = client.get(f"{API}terms/", params={"q": "вокруг"}, headers=headers_a).json()
    assert [t["title"] for t in found] == ["Middleware"]
    assert found[0]["code"] == code and found[0]["usage"] == ""
    assert client.get(f"{API}terms/", params={"q": "__call__"}, headers=headers_a).json()
    assert client.get(f"{API}terms/", params={"q": "нет такого"}, headers=headers_a).json() == []


def test_track_counts_rename_move_topic_and_cascade(client, headers_a):
    topic = make_topic(client, headers_a)
    make_terms(client, headers_a, topic["id"], 3)
    tracks = client.get(f"{API}tracks/", headers=headers_a).json()
    assert tracks[0]["topic_count"] == 1 and tracks[0]["term_count"] == 3
    track_id = tracks[0]["id"]
    renamed = client.patch(f"{API}tracks/{track_id}", json={"title": "Python Backend"},
                           headers=headers_a).json()  # fmt: skip
    assert renamed["title"] == "Python Backend"
    other = post(client, headers_a, "tracks/", {"title": "AI"})
    moved = client.patch(f"{API}topics/{topic['id']}", json={"track_id": other["id"]},
                         headers=headers_a).json()  # fmt: skip
    assert moved["track_id"] == other["id"] and moved["term_count"] == 3
    assert client.delete(f"{API}tracks/{other['id']}", headers=headers_a).status_code == 204
    assert client.get(f"{API}terms/", headers=headers_a).json() == []


def test_foreign_parents_are_hidden(client, headers_a, headers_b):
    topic = make_topic(client, headers_a)
    [term_id] = make_terms(client, headers_a, topic["id"], 1)
    lang = post(client, headers_a, "languages/", {"name": "French", "locale": "fr"})
    word = post(client, headers_a, "words/", {"language_id": lang["id"], "expression": "chat",
                                              "translation": "кошка"})  # fmt: skip
    for path in (f"topics/{topic['id']}", f"terms/{term_id}", f"words/{word['id']}",
                 f"languages/{lang['id']}"):  # fmt: skip
        assert client.patch(f"{API}{path}", json={}, headers=headers_b).status_code == 404
        assert client.delete(f"{API}{path}", headers=headers_b).status_code == 404
    assert client.get(f"{API}words/{word['id']}/examples/", headers=headers_b).status_code == 404
    ex = post(client, headers_b, f"words/{word['id']}/examples/", {"sentence": "x"}, 404)
    assert ex["detail"] == "Не найдено."
    post(client, headers_b, "terms/", {"topic_id": topic["id"], "title": "x",
                                       "definition": "y"}, 400)  # fmt: skip
    post(client, headers_b, "topics/", {"track_id": topic["track_id"], "title": "x"}, 400)
    post(client, headers_b, "words/", {"language_id": lang["id"], "expression": "a",
                                       "translation": "b"}, 400)  # fmt: skip
    post(client, headers_b, "practice/", {"topic_id": topic["id"]}, 400)
    assert client.get(f"{API}terms/", headers=headers_b).json() == []
    assert client.get(f"{API}words/", params={"language_id": lang["id"]},
                      headers=headers_b).json() == []  # fmt: skip
    practice = post(client, headers_a, "practice/", {"topic_id": topic["id"]}, 200)
    assert client.get(f"{API}practice/{practice['id']}", headers=headers_b).status_code == 404


# --- §7 test 21: practice over one topic ------------------------------------------------


def test_practice_django_stop_continue_and_retry_round(client, headers_a):
    django = make_topic(client, headers_a, "Django")
    python = post(client, headers_a, "topics/", {"track_id": django["track_id"],
                                                 "title": "Python"})  # fmt: skip
    django_ids = set(make_terms(client, headers_a, django["id"], 4, "Django"))
    python_ids = set(make_terms(client, headers_a, python["id"], 3, "Python"))

    practice = post(client, headers_a, "practice/", {"topic_id": django["id"]}, 200)
    assert (practice["position"], practice["total"], practice["resumed"]) == (1, 4, False)
    seen = [practice["card"]["id"]]
    practice = answer(client, headers_a, practice, "retry")
    seen.append(practice["card"]["id"])
    stale = post(client, headers_a, f"practice/{practice['id']}/answer",
                 {"card_id": seen[0], "result": "remember"}, 200)  # fmt: skip
    assert stale["position"] == 2 and stale["card"]["id"] == seen[1]

    # stop and come back: «Продолжить» gives the same session and position
    again = post(client, headers_a, "practice/", {"topic_id": django["id"]}, 200)
    assert again["id"] == practice["id"] and again["resumed"] is True
    assert (again["position"], again["card"]["id"]) == (2, seen[1])

    practice = answer(client, headers_a, again, "remember")
    practice = answer(client, headers_a, practice, "retry")
    seen.append(practice["card"]["id"])
    practice = answer(client, headers_a, practice, "remember")
    assert set(seen) | {practice["card"]["id"]} <= django_ids
    assert not (set(seen) & python_ids)

    # the repeat round has only the «Ещё раз» cards
    assert practice["retry_round"] is True and practice["total"] == 2
    retry_cards = {practice["card"]["id"]}
    practice = answer(client, headers_a, practice, "remember")
    retry_cards.add(practice["card"]["id"])
    practice = answer(client, headers_a, practice, "remember")
    assert practice["finished"] is True and practice["card"] is None
    assert len(retry_cards) == 2 and retry_cards <= django_ids

    # after the end «Повторить» starts a new session
    fresh = post(client, headers_a, "practice/", {"topic_id": django["id"]}, 200)
    assert fresh["id"] != practice["id"] and fresh["position"] == 1


def test_restart_and_deleted_cards_are_skipped(client, headers_a):
    topic = make_topic(client, headers_a)
    make_terms(client, headers_a, topic["id"], 3)
    practice = post(client, headers_a, "practice/", {"topic_id": topic["id"]}, 200)
    practice = answer(client, headers_a, practice, "remember")
    current = practice["card"]["id"]
    assert client.delete(f"{API}terms/{current}", headers=headers_a).status_code == 204
    state = client.get(f"{API}practice/{practice['id']}", headers=headers_a).json()
    assert state["total"] == 2 and state["position"] == 2 and state["card"]["id"] != current
    restarted = post(client, headers_a, "practice/", {"topic_id": topic["id"], "restart": True},
                     200)  # fmt: skip
    assert restarted["id"] != practice["id"] and restarted["position"] == 1


def test_empty_topic_practice_is_finished_at_once(client, headers_a):
    topic = make_topic(client, headers_a)
    practice = post(client, headers_a, "practice/", {"topic_id": topic["id"]}, 200)
    assert practice["finished"] is True and practice["total"] == 0


# --- §7 test 22: dictionaries -----------------------------------------------------------


def test_dictionary_directions_examples_and_scripts(client, headers_a):
    ko = post(client, headers_a, "languages/", {"name": "Корейский", "locale": "ko"})
    ar = post(client, headers_a, "languages/", {"name": "Арабский", "locale": "ar",
                                                "direction": "rtl"})  # fmt: skip
    word = post(client, headers_a, "words/", {
        "language_id": ko["id"], "expression": "공부하다", "translation": "учиться",
        "pronunciation": "gongbuhada",
        "examples": [{"sentence": "도서관에서 공부해요.", "translation": "Я учусь в библиотеке."},
                     {"sentence": "같이 공부할까요?", "translation": "Позанимаемся вместе?"}],
    })  # fmt: skip
    assert [e["translation"] for e in word["examples"]] == ["Я учусь в библиотеке.",
                                                            "Позанимаемся вместе?"]  # fmt: skip
    arabic = "مَكْتَبَة"
    post(client, headers_a, "words/", {"language_id": ar["id"], "expression": arabic,
                                       "translation": "библиотека"})  # fmt: skip
    # same spelling, another meaning is allowed
    post(client, headers_a, "words/", {"language_id": ar["id"], "expression": arabic,
                                       "translation": "книжный магазин"})  # fmt: skip
    found = client.get(f"{API}words/", params={"language_id": ar["id"], "q": arabic},
                       headers=headers_a).json()  # fmt: skip
    assert len(found) == 2 and {w["expression"] for w in found} == {arabic}
    assert client.get(f"{API}words/", params={"q": "공부"}, headers=headers_a).json()[0][
        "expression"] == "공부하다"  # fmt: skip
    assert client.get(f"{API}languages/{ar['id']}", headers=headers_a).json()["word_count"] == 2

    forward = post(client, headers_a, "practice/", {"language_id": ko["id"]}, 200)
    assert forward["direction"] == "word_translation"
    assert (forward["card"]["front"], forward["card"]["back"]) == ("공부하다", "учиться")
    assert len(forward["card"]["examples"]) == 2
    reverse = {"language_id": ko["id"], "direction": "translation_word"}
    backward = post(client, headers_a, "practice/", reverse, 200)
    assert backward["id"] != forward["id"]
    assert (backward["card"]["front"], backward["card"]["back"]) == ("учиться", "공부하다")
    # each direction keeps its own state
    answer(client, headers_a, backward, "remember")
    again = post(client, headers_a, "practice/", {"language_id": ko["id"]}, 200)
    assert again["id"] == forward["id"] and again["finished"] is False


def test_examples_reorder_and_delete(client, headers_a):
    lang = post(client, headers_a, "languages/", {"name": "French", "locale": "fr"})
    word = post(client, headers_a, "words/", {
        "language_id": lang["id"], "expression": "lire", "translation": "читать",
        "examples": [{"sentence": "A"}, {"sentence": "B"}],
    })  # fmt: skip
    url = f"{API}words/{word['id']}/examples/"
    c = post(client, headers_a, f"words/{word['id']}/examples/", {"sentence": "C",
                                                                  "translation": "Ц"})  # fmt: skip
    assert c["position"] == 2
    client.patch(f"{url}{c['id']}", json={"position": 0}, headers=headers_a)
    assert [e["sentence"] for e in client.get(url, headers=headers_a).json()] == ["C", "A", "B"]
    client.delete(f"{url}{word['examples'][0]['id']}", headers=headers_a)
    rows = client.get(url, headers=headers_a).json()
    assert [(e["sentence"], e["position"]) for e in rows] == [("C", 0), ("B", 1)]


def test_practice_needs_exactly_one_target(client, headers_a):
    post(client, headers_a, "practice/", {}, 422)
    post(client, headers_a, "practice/", {"topic_id": 1, "language_id": 1}, 422)
