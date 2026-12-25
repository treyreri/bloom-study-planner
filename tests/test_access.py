"""Users never see or change each other's data (spec §7 test 1, test 2 for the new routes)."""

from datetime import UTC, datetime

import pytest

from app.models.braindump import BrainDumpItem
from app.models.diary import WeeklyReflection
from app.models.focus import FocusSession
from app.models.goals import Goal, Milestone
from app.models.habits import Habit
from app.models.journal import JournalEntry, JournalPhoto, Tag
from app.models.routines import Routine, RoutineStep
from app.models.study import Deadline, DeadlineKind, ScheduleSlot
from app.models.wishlist import WishItem
from tests.factories import make_plan, make_subject, make_task


@pytest.fixture
def b_objects(db, user_b):
    """One object of each kind owned by user B: {url prefix: id}."""
    plan = make_plan(db, user_b, 2099, 5)
    task = make_task(db, user_b, plan, title="Секрет B")
    subject = make_subject(db, user_b, "Предмет B")
    deadline = Deadline(user_id=user_b.id, subject_id=subject.id, title="Дедлайн B",
                        kind=DeadlineKind.exam, due_date=plan_date(plan))  # fmt: skip
    slot = ScheduleSlot(user_id=user_b.id, subject_id=subject.id, weekday=1,
                        start_time="09:00", end_time="10:00")  # fmt: skip
    habit = Habit(user_id=user_b.id, title="Привычка B")
    reflection = WeeklyReflection(user_id=user_b.id, week_start=plan_date(plan), mood=3)
    entry = JournalEntry(user_id=user_b.id, title="Запись B", date=plan_date(plan))
    tag = Tag(user_id=user_b.id, name="секрет")
    dump = BrainDumpItem(user_id=user_b.id, text="Мысль B")
    wish = WishItem(user_id=user_b.id, title="Желание B", date=plan_date(plan))
    db.add_all([deadline, slot, habit, reflection, entry, tag, dump, wish])
    db.flush()
    photo = JournalPhoto(entry_id=entry.id, image_path="journal/b.png")
    goal = Goal(user_id=user_b.id, title="Цель B", start_date=plan_date(plan))
    routine = Routine(user_id=user_b.id, title="Рутина B", steps=[RoutineStep(title="Шаг B")])
    focus = FocusSession(user_id=user_b.id, task_id=task.id, planned_min=25,
                         started_at=datetime.now(UTC))  # fmt: skip
    db.add_all([photo, goal, routine, focus])
    db.flush()
    milestone = Milestone(goal_id=goal.id, title="Этап B")
    db.add(milestone)
    db.commit()
    return {"months": plan.id, "tasks": task.id, "subjects": subject.id,
            "deadlines": deadline.id, "schedule": slot.id, "habits": habit.id,
            "reflections": reflection.id, "journal": entry.id, "tags": tag.id,
            "braindump": dump.id, "wishlist": wish.id, "photo": photo.id, "goals": goal.id,
            "milestones": milestone.id, "routines": routine.id, "step": routine.steps[0].id,
            "focus-sessions": focus.id}  # fmt: skip


def plan_date(plan):
    from datetime import date

    return date(plan.year, plan.month, 15)


RESOURCES = [
    "months", "tasks", "subjects", "deadlines", "schedule", "habits", "reflections",
    "journal", "tags", "braindump", "wishlist", "goals", "milestones", "routines",
]  # fmt: skip


@pytest.mark.parametrize("resource", RESOURCES)
def test_lists_do_not_show_other_users_objects(client, headers_a, b_objects, resource):
    body = client.get(f"/api/v1/{resource}/", headers=headers_a).json()
    items = body["items"] if isinstance(body, dict) else body
    assert items == []


@pytest.mark.parametrize("resource", RESOURCES)
def test_other_users_object_by_id_is_404(client, headers_a, headers_b, b_objects, resource):
    url = f"/api/v1/{resource}/{b_objects[resource]}"
    assert client.get(url, headers=headers_a).status_code == 404
    assert client.patch(url, json={}, headers=headers_a).status_code == 404
    assert client.delete(url, headers=headers_a).status_code == 404
    assert client.get(url, headers=headers_b).status_code == 200  # still there for B


@pytest.mark.parametrize("path", ["tasks/{tasks}/toggle", "tasks/{tasks}/move-tomorrow"])
def test_other_users_task_actions_are_404(client, headers_a, b_objects, path):
    assert client.post(f"/api/v1/{path.format(**b_objects)}", headers=headers_a).status_code == 404


@pytest.mark.parametrize("path", ["months/{months}/calendar", "months/{months}/garden"])
def test_other_users_month_views_are_404(client, headers_a, b_objects, path):
    assert client.get(f"/api/v1/{path.format(**b_objects)}", headers=headers_a).status_code == 404


def test_other_users_habit_streak_is_404(client, headers_a, b_objects):
    url = f"/api/v1/habits/{b_objects['habits']}/streak"
    assert client.get(url, headers=headers_a).status_code == 404


def test_pomodoro_list_shows_only_own_sessions(client, db, user_b, headers_a):
    from datetime import UTC, datetime

    from app.models.focus import PomodoroSession

    db.add(PomodoroSession(user_id=user_b.id, started_at=datetime.now(UTC), duration_min=25))
    db.commit()
    assert client.get("/api/v1/pomodoro/", headers=headers_a).json() == []


EXTRA = [
    "tasks/today", "deadlines/upcoming", "flowers", "pomodoro", "pomodoro/stats",
    "journal/archive", "journal/on-this-day", "focus-sessions", "focus-sessions/stats",
]  # fmt: skip


@pytest.mark.parametrize("resource", RESOURCES + EXTRA)
def test_routes_require_token(client, resource):
    assert client.get(f"/api/v1/{resource}/").status_code == 401


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "journal/{journal}/related"),
        ("post", "journal/{journal}/photos"),
        ("delete", "journal/{journal}/photos/{photo}"),
        ("post", "braindump/{braindump}/convert"),
        ("post", "wishlist/{wishlist}/done"),
        ("post", "wishlist/{wishlist}/image"),
    ],
)
def test_other_users_stage7_actions_are_404(client, headers_a, b_objects, method, path):
    url = f"/api/v1/{path.format(**b_objects)}"
    kwargs = {}
    if path.endswith("photos"):
        kwargs["files"] = {"photo": ("x.png", b"x", "image/png")}
    elif path.endswith("image"):
        kwargs["files"] = {"image": ("x.png", b"x", "image/png")}
    elif path.endswith("convert"):
        kwargs["json"] = {"type": "journal"}
    assert getattr(client, method)(url, headers=headers_a, **kwargs).status_code == 404


def test_journal_search_does_not_leak_other_users_tags(client, headers_a, b_objects):
    assert client.get("/api/v1/journal/?search=секрет", headers=headers_a).json() == []
    assert client.get("/api/v1/journal/?tag=секрет", headers=headers_a).json() == []


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "goals/{goals}/journey"),
        ("post", "routines/{routines}/steps/{step}/check"),
        ("post", "routines/{routines}/to-tasks"),
        ("get", "focus-sessions/{focus-sessions}"),
        ("post", "focus-sessions/{focus-sessions}/pause"),
        ("post", "focus-sessions/{focus-sessions}/finish"),
    ],
)
def test_other_users_stage8_actions_are_404(client, headers_a, b_objects, method, path):
    url = "/api/v1/" + path.format_map(b_objects)
    kwargs = {"json": {"date": "2099-05-20"}} if path.endswith("to-tasks") else {}
    assert getattr(client, method)(url, headers=headers_a, **kwargs).status_code == 404


def test_focus_sessions_list_is_own_only(client, headers_a, b_objects):
    assert client.get("/api/v1/focus-sessions/", headers=headers_a).json() == []


@pytest.mark.parametrize("route", ["review", "reset"])
def test_review_and_reset_need_token(client, route):
    assert client.get(f"/api/v1/{route}").status_code == 401


def test_reset_cannot_touch_other_users_tasks(client, headers_a, b_objects):
    body = {"action": "delete", "task_ids": [b_objects["tasks"]]}
    assert client.post("/api/v1/reset/tasks", json=body, headers=headers_a).status_code == 404


REMOVED_API = ["worlds/", "worlds/1", "decor/inventory", "garden/progress", "seasons/current",
               "achievements/", "valley/", "activity/streak"]  # fmt: skip


@pytest.mark.parametrize("path", REMOVED_API)
def test_game_routes_are_gone(client, headers_a, path):
    """v5.0 removed the game layer: its API answers 404 even with a token."""
    assert client.get(f"/api/v1/{path}", headers=headers_a).status_code == 404


def test_bouquets_need_token(client):
    assert client.get("/api/v1/garden/bouquets").status_code == 401


# --- v5.0 sections: universities, terms, languages, practice, writing, Future Me ---------


@pytest.fixture
def b_v5(db, user_b):
    """One object of each v5.0 kind owned by user B: {url prefix: id}."""
    from datetime import date

    from app.models.admissions import Application
    from app.models.learning import Language, Practice, Term, Topic, Track, Word
    from app.models.writing import Letter, Prompt, WritingEntry

    app = Application(user_id=user_b.id, university="Вуз B", deadline_date=date(2027, 1, 15),
                      timezone="Asia/Dushanbe")  # fmt: skip
    track = Track(user_id=user_b.id, title="Трек B")
    topic = Topic(track=track, title="Тема B")
    term = Term(topic=topic, title="Термин B", definition="Секрет B")
    language = Language(user_id=user_b.id, name="Язык B", locale="ko")
    word = Word(language=language, expression="비밀", translation="секрет")
    prompt = Prompt(owner_id=user_b.id, locale="ko", genre="letter", question="Вопрос B?")
    letter = Letter(user_id=user_b.id, envelope_title="Конверт B", body="Письмо B",
                    open_date=date(2027, 6, 17), timezone="Asia/Dushanbe")  # fmt: skip
    db.add_all([app, track, topic, term, language, word, prompt, letter])
    db.flush()
    entry = WritingEntry(language_id=language.id, title="Текст B", body="Секрет B")
    practice = Practice(user_id=user_b.id, topic_id=topic.id, direction="term",
                        ordered_ids=[term.id])  # fmt: skip
    db.add_all([entry, practice])
    db.commit()
    return {"applications": app.id, "tracks": track.id, "topics": topic.id, "terms": term.id,
            "languages": language.id, "words": word.id, "prompts": prompt.id,
            "letters": letter.id, "writing": entry.id, "practice": practice.id}  # fmt: skip


V5_RESOURCES = ["applications", "tracks", "topics", "terms", "languages", "words", "writing",
                "letters"]  # fmt: skip


@pytest.mark.parametrize("resource", V5_RESOURCES)
def test_v5_lists_hide_other_users_objects(client, headers_a, b_v5, resource):
    assert client.get(f"/api/v1/{resource}/", headers=headers_a).json() == []


@pytest.mark.parametrize("resource", [*V5_RESOURCES, "prompts"])
def test_v5_other_users_object_is_404(client, headers_a, b_v5, resource):
    url = f"/api/v1/{resource}/{b_v5[resource]}"
    if resource not in ("tracks", "topics", "prompts"):  # no GET by id for these
        assert client.get(url, headers=headers_a).status_code == 404
    assert (
        client.patch(url, json={"revision": 1, "title": "x"}, headers=headers_a).status_code == 404
    )
    assert client.delete(url, headers=headers_a).status_code == 404


def test_v5_other_users_nested_actions_are_404(client, headers_a, b_v5):
    p = b_v5
    for method, path in (("get", f"practice/{p['practice']}"),
                         ("post", f"practice/{p['practice']}/answer"),
                         ("get", f"words/{p['words']}/examples/"),
                         ("get", f"applications/{p['applications']}/documents/"),
                         ("post", f"letters/{p['letters']}/seal"),
                         ("post", f"letters/{p['letters']}/open")):  # fmt: skip
        kwargs = {"json": {"card_id": 1, "result": "remember"}} if "answer" in path else {}
        response = getattr(client, method)(f"/api/v1/{path}", headers=headers_a, **kwargs)
        assert response.status_code == 404, path
    assert "Вопрос B?" not in client.get("/api/v1/prompts/", headers=headers_a).text


@pytest.mark.parametrize("resource", [*V5_RESOURCES, "prompts"])
def test_v5_routes_require_token(client, resource):
    assert client.get(f"/api/v1/{resource}/").status_code == 401
