"""Spec §10: the 5-minute defense scenario, step by step, on the demo data (bloom_test only)."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.services import letters as letters_service
from scripts.seed_demo import load_demo_user, load_reference

TODAY = date(2026, 12, 25)
API = "/api/v1"
STAGES = ["sprout", "stem", "bud", "bloom"]


@pytest.fixture
def demo(client, db, monkeypatch):
    # the letters' clock is the seed day, so the sealed letter (seed day + 6 months) stays sealed
    monkeypatch.setattr(letters_service, "utc_now", lambda: datetime(2026, 12, 25, 9, tzinfo=UTC))
    load_reference(db)
    load_demo_user(db, today=TODAY)
    response = client.post(
        f"{API}/auth/login", data={"username": "demo", "password": "bloom-demo-2026"}
    )
    assert response.status_code == 200
    client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
    return client


def test_step1_completing_tasks_grows_the_flower(demo):
    month = next(m for m in demo.get(f"{API}/months/").json()
                 if (m["year"], m["month"]) == (TODAY.year, TODAY.month))  # fmt: skip
    start = demo.get(f"{API}/months/{month['id']}/garden").json()
    open_tasks = demo.get(
        f"{API}/tasks/", params={"month_plan_id": month["id"], "is_done": False}
    ).json()["items"]
    garden = start
    for task in open_tasks:
        assert demo.post(f"{API}/tasks/{task['id']}/toggle").json()["is_done"] is True
        garden = demo.get(f"{API}/months/{month['id']}/garden").json()
        assert garden["done"] > start["done"]
        if garden["stage"] != start["stage"]:
            break
    assert STAGES.index(garden["stage"]) > STAGES.index(start["stage"])
    assert garden["sprite"].endswith(f"/{garden['stage']}.svg")


def test_step2_documents_of_two_applications_are_independent(demo):
    first, second = demo.get(f"{API}/applications/").json()
    docs = demo.get(f"{API}/applications/{first['id']}/documents/").json()
    essay = next(d for d in docs if not d["ready"])
    url = f"{API}/applications/{first['id']}/documents/{essay['id']}"
    assert demo.patch(url, json={"ready": True}).json()["ready"] is True
    other = demo.get(f"{API}/applications/{second['id']}/documents/").json()
    same_title = next(d for d in other if d["title"] == essay["title"])
    assert same_title["ready"] is False
    assert demo.get(f"{API}/applications/{second['id']}").json()["ready_count"] == 0


def test_step3_queryset_again_and_english_example(demo):
    django = next(t for t in demo.get(f"{API}/topics/").json() if t["title"] == "Django")
    practice = demo.post(f"{API}/practice/", json={"topic_id": django["id"]}).json()
    assert practice["total"] == 4 and practice["card"]["front"]
    while not practice["retry_round"] and not practice["finished"]:
        card = practice["card"]
        result = "retry" if card["front"] == "QuerySet" else "remember"
        practice = demo.post(f"{API}/practice/{practice['id']}/answer",
                             json={"card_id": card["id"], "result": result}).json()  # fmt: skip
    # «Ещё раз»: a second round with only QuerySet
    assert practice["retry_round"] is True and practice["total"] == 1
    assert practice["card"]["front"] == "QuerySet"
    last = {"card_id": practice["card"]["id"], "result": "remember"}
    done = demo.post(f"{API}/practice/{practice['id']}/answer", json=last).json()
    assert done["finished"] is True

    english = next(x for x in demo.get(f"{API}/languages/").json() if x["name"] == "Английский")
    cards = demo.post(f"{API}/practice/", json={"language_id": english["id"]}).json()
    while not cards["card"]["examples"]:
        step = {"card_id": cards["card"]["id"], "result": "remember"}
        cards = demo.post(f"{API}/practice/{cards['id']}/answer", json=step).json()
    example = cards["card"]["examples"][0]
    assert example["sentence"] and example["translation"]


def test_step4_prompt_text_and_saved_draft(demo):
    english = next(x for x in demo.get(f"{API}/languages/").json() if x["name"] == "Английский")
    prompt = demo.post(f"{API}/prompts/draw", json={"language_id": english["id"]}).json()
    assert prompt["locale"] == "en" and prompt["question"]
    entry = demo.post(f"{API}/writing/", json={
        "language_id": english["id"], "prompt_snapshot": prompt["question"], "body": "Dear",
    }).json()  # fmt: skip
    change = {"revision": entry["revision"], "body": "Dear future me,"}
    saved = demo.patch(f"{API}/writing/{entry['id']}", json=change).json()
    again = demo.get(f"{API}/writing/{entry['id']}").json()
    assert again["status"] == "draft" and again["body"] == "Dear future me,"
    assert again["prompt_snapshot"] == prompt["question"] and again["revision"] == saved["revision"]
    drafts = [e for e in demo.get(f"{API}/writing/").json() if e["status"] == "draft"]
    assert {e["title"] for e in drafts} >= {"The squeaky floorboard"}


def test_step5_class_times_shared_items_long_term_goal(demo):
    slots = demo.get(f"{API}/schedule/").json()
    monday = [s for s in slots if s["weekday"] == 0]
    assert [s["start_time"][:5] for s in sorted(monday, key=lambda s: s["start_time"])] == [
        "09:00",
        "10:45",
    ]
    week_monday = TODAY - timedelta(days=TODAY.weekday())
    bag = demo.get(f"{API}/bag/{week_monday.isoformat()}").json()
    laptop = next(i for i in bag["items"] if i["key"] == "ноутбук")
    assert len(laptop["subjects"]) == 2  # one line for SQL and Python
    goals = demo.get(f"{API}/goals/", params={"long_term": True}).json()
    assert goals and all(g["long_term"] for g in goals)


def test_step6_sealed_letter_refuses_and_old_letter_opens(demo):
    sealed = next(x for x in demo.get(f"{API}/letters/").json()
                  if x["envelope_title"] == "Первое лето после школы")  # fmt: skip
    early = demo.post(f"{API}/letters/{sealed['id']}/open")
    assert early.status_code == 403 and "body" not in early.text

    new = demo.post(f"{API}/letters/", json={
        "envelope_title": "После защиты", "body": "Ты это сделал(а)!",
        "open_date": (letters_service.utc_now().date() + timedelta(days=30)).isoformat(),
    }).json()  # fmt: skip
    assert demo.post(f"{API}/letters/{new['id']}/seal").json()["status"] == "sealed"
    refused = demo.post(f"{API}/letters/{new['id']}/open")
    assert refused.status_code == 403 and "Ты это сделал" not in refused.text
    assert demo.get(f"{API}/letters/{new['id']}").json()["body"] is None

    ready = next(x for x in demo.get(f"{API}/letters/").json()
                 if x["envelope_title"] == "Перед первым экзаменом")  # fmt: skip
    opened = demo.post(f"{API}/letters/{ready['id']}/open")
    assert opened.status_code == 200 and opened.json()["body"].startswith("Экзамен позади")
