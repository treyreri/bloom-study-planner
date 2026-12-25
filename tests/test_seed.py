"""scripts/seed_demo.py: reference data and the demo user (spec §7), safe to re-run."""

from datetime import date

import pytest
from sqlalchemy import func, select

from app.models.garden import Flower
from app.models.habits import Habit
from app.models.planner import MonthPlan, Quote, Task
from app.models.user import User
from scripts.seed_demo import add_months, load_demo_user, load_reference
from tests.conftest import make_user

TODAY = date(2026, 12, 25)


def count(db, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def test_seed_twice_does_not_duplicate(db):
    for _ in range(2):
        load_reference(db)
        load_demo_user(db, today=TODAY)
    assert count(db, Flower) == 8
    assert count(db, User) == 1
    assert count(db, Quote) == len(set(db.scalars(select(Quote.text))))


def test_demo_user_has_data_around_today(db):
    load_reference(db)
    user = load_demo_user(db, today=TODAY)
    plans = db.scalars(select(MonthPlan).where(MonthPlan.user_id == user.id)).all()
    assert len(plans) == 4
    finished = [p for p in plans if (p.year, p.month) != (2026, 12)]
    assert all(p.final_stage for p in finished)
    assert {p.final_stage for p in finished} == {"bloom", "bud", "stem"}
    today_tasks = db.scalar(select(func.count()).where(Task.user_id == user.id, Task.date == TODAY))
    assert today_tasks == 4
    assert count(db, Habit) == 3
    assert user.profile.display_name == "Алиса"


def test_demo_photo(db):
    """One demo diary entry has a generated photo; a re-run keeps one file and one row."""
    from app.core.config import settings
    from app.models.journal import JournalPhoto
    from scripts.seed_demo import DEMO_PHOTO

    load_reference(db)
    load_demo_user(db, today=TODAY)
    load_demo_user(db, today=TODAY)  # a re-run overwrites the same file
    paths = db.scalars(select(JournalPhoto.image_path)).all()
    assert paths == [DEMO_PHOTO]
    assert (settings.MEDIA_DIR / DEMO_PHOTO).read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_demo_login_works(client, db):
    load_reference(db)
    load_demo_user(db, today=TODAY)
    response = client.post(
        "/api/v1/auth/login", data={"username": "demo", "password": "bloom-demo-2026"}
    )
    assert response.status_code == 200


def test_real_user_called_demo_is_not_touched(db):
    load_reference(db)
    make_user(db, "demo")
    user = db.scalar(select(User).where(User.username == "demo"))
    user.email = "real@example.com"
    db.commit()
    with pytest.raises(SystemExit):
        load_demo_user(db, today=TODAY)
    assert db.scalar(select(User).where(User.username == "demo")).email == "real@example.com"


def _demo_client(client, db):
    load_reference(db)
    load_demo_user(db, today=TODAY)
    response = client.post(
        "/api/v1/auth/login", data={"username": "demo", "password": "bloom-demo-2026"}
    )
    assert response.status_code == 200
    return client


def test_demo_has_v5_study_data(client, db):
    """§7: two applications, two classes sharing a thing, a long-term goal."""
    from datetime import timedelta

    demo = _demo_client(client, db)
    apps = demo.get("/api/v1/applications/").json()
    assert len(apps) == 2 and {a["program"] for a in apps} == {"Computer Science", "Data Science"}
    assert (apps[0]["ready_count"], apps[0]["total"]) == (2, 4)
    monday = TODAY - timedelta(days=TODAY.weekday())
    bag = demo.get(f"/api/v1/bag/{monday.isoformat()}").json()
    laptop = [i for i in bag["items"] if i["key"] == "ноутбук"]
    assert len(laptop) == 1 and {s["name"] for s in laptop[0]["subjects"]} == {"SQL", "Python"}
    long_goals = demo.get("/api/v1/goals/", params={"long_term": True}).json()
    titles = {g["title"]: g for g in long_goals}
    assert titles["Арабский до C1 за два года"]["milestones_total"] == 5
    assert titles["Прочитать 24 книги за год"]["progress"] == 38  # 9 of 24


def test_demo_has_terms_and_dictionaries(client, db):
    """§7, §10 step 3: Python and Django (QuerySet), Korean and English dictionaries."""
    demo = _demo_client(client, db)
    topics = {t["title"]: t for t in demo.get("/api/v1/topics/").json()}
    assert {"Python", "Django"} <= set(topics) and topics["Django"]["term_count"] == 4
    middleware = demo.get("/api/v1/terms/", params={"q": "Middleware"}).json()[0]
    assert "    def __call__(self, request):" in middleware["code"]
    languages = {lang["name"]: lang for lang in demo.get("/api/v1/languages/").json()}
    assert set(languages) == {"Корейский", "Английский"}
    assert languages["Английский"]["locale"] == "en"
    queryset = demo.get("/api/v1/terms/", params={"q": "QuerySet"}).json()
    assert [t["title"] for t in queryset] == ["QuerySet"]
    assert queryset[0]["topic_id"] == topics["Django"]["id"]
    english = demo.get("/api/v1/words/", params={"language_id": languages["Английский"]["id"]})
    with_examples = [w for w in english.json() if w["examples"]]
    assert with_examples and with_examples[0]["examples"][0]["translation"]
    pear = demo.get("/api/v1/words/", params={"q": "배"}).json()
    assert {w["translation"] for w in pear if w["expression"] == "배"} == {"груша", "живот"}


def test_demo_has_prompts_letters_and_writing(client, db, monkeypatch):
    """§7: Writing prompts (5 per genre in EN/FR/KO), a test letter and one whose date passed."""
    from collections import Counter
    from datetime import UTC, datetime

    from app.services import letters as letters_service

    monkeypatch.setattr(letters_service, "utc_now", lambda: datetime(2026, 12, 25, 9, tzinfo=UTC))

    from sqlalchemy import select

    from app.models.writing import Prompt

    demo = _demo_client(client, db)
    shared = db.scalars(select(Prompt).where(Prompt.owner_id.is_(None))).all()
    counts = Counter((p.locale, p.genre) for p in shared)
    assert len(counts) == 15 and set(counts.values()) == {5}
    load_reference(db)  # idempotent
    assert len(db.scalars(select(Prompt)).all()) == 75
    letters = {x["envelope_title"]: x for x in demo.get("/api/v1/letters/").json()}
    assert letters["Первое лето после школы"]["status"] == "sealed"
    # seed day + 6 months (25.12.2026 → 25.06.2027), midnight in Asia/Dushanbe (UTC+5)
    assert letters["Первое лето после школы"]["open_date"] == "2027-06-25"
    assert letters["Первое лето после школы"]["unlock_at"].startswith("2027-06-24T19:00:00")
    assert letters["Перед первым экзаменом"]["status"] == "ready"
    entries = demo.get("/api/v1/writing/").json()
    assert {e["status"] for e in entries} == {"draft", "done"}
    drafts = [e for e in entries if e["status"] == "draft"]
    assert len(drafts) == 1 and drafts[0]["prompt_snapshot"]  # §10 step 4: a draft from a prompt
    ready = demo.get(f"/api/v1/letters/{letters['Перед первым экзаменом']['id']}").json()
    assert ready["body"] is None  # still closed until it is opened


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 12, 25), date(2027, 6, 25)),
        (date(2026, 8, 31), date(2027, 2, 28)),
        (date(2027, 8, 31), date(2028, 2, 29)),
        (date(2026, 6, 30), date(2026, 12, 30)),
    ],
)
def test_sealed_demo_letter_opens_six_months_after_seeding(day, expected):
    assert add_months(day, 6) == expected
