"""Weekly reflections (spec §3.15, §5.6)."""

URL = "/api/v1/reflections/"


def payload(**extra):
    return {"week_start": "2026-12-21", "mood": 4, "proud_of": "Сдала лабу"} | extra


def test_create_and_list(client, headers_a):
    assert client.post(URL, json=payload(), headers=headers_a).status_code == 201
    client.post(URL, json=payload(week_start="2026-12-28"), headers=headers_a)
    weeks = [r["week_start"] for r in client.get(URL, headers=headers_a).json()]
    assert weeks == ["2026-12-28", "2026-12-21"]


def test_one_reflection_per_week(client, headers_a):
    client.post(URL, json=payload(), headers=headers_a)
    assert client.post(URL, json=payload(mood=2), headers=headers_a).status_code == 409


def test_week_must_start_on_monday_and_mood_range(client, headers_a):
    assert (
        client.post(URL, json=payload(week_start="2026-12-22"), headers=headers_a).status_code
        == 422
    )
    assert client.post(URL, json=payload(mood=6), headers=headers_a).status_code == 422


def test_update_to_taken_week_is_409(client, headers_a):
    client.post(URL, json=payload(), headers=headers_a)
    other = client.post(URL, json=payload(week_start="2026-12-28"), headers=headers_a).json()
    response = client.patch(f"{URL}{other['id']}", json={"week_start": "2026-12-21"},
                            headers=headers_a)  # fmt: skip
    assert response.status_code == 409
