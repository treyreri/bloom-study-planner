"""Worlds, decor, Memory Corner, achievements, Garden Progress (§3.10–3.14, §3.18), §7 test 5."""

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.timeutils import local_today
from app.models.achievements import Achievement, UserAchievement
from app.models.journal import JournalEntry
from app.models.planner import MonthPlan
from app.models.worlds import Decor, GardenWorld, UserDecor
from app.services import achievements
from tests.factories import make_plan

API = "/api/v1"


def give_decor(db, user, code):
    decor = db.scalar(select(Decor).where(Decor.code == code))
    item = UserDecor(user_id=user.id, decor_id=decor.id, source="test")
    db.add(item)
    db.commit()
    return item


def world_id(db, theme):
    return db.scalar(select(GardenWorld.id).where(GardenWorld.theme == theme))


def add_bouquets(db, user, n, stage="bud"):
    today = local_today()
    first = today.replace(day=1)
    for i in range(1, n + 1):
        day = first
        for _ in range(i):
            day = (day - timedelta(days=1)).replace(day=1)
        make_plan(db, user, day.year, day.month, final_stage=stage)


def test_first_world_open_others_locked_with_hint(client, headers_a, reference):
    worlds = client.get(f"{API}/worlds/", headers=headers_a).json()
    by_theme = {w["theme"]: w for w in worlds}
    assert by_theme["my-garden"]["unlocked"] is True
    assert by_theme["sakura-alley"]["unlocked"] is False
    assert by_theme["sakura-alley"]["unlock_hint"] == "2 собранных букета"
    assert by_theme["sakura-alley"]["progress"] == {"current": 0, "needed": 2}
    assert by_theme["pearl-lagoon"]["unlock_hint"] == "5 достижений"
    assert by_theme["moon-garden"]["unlock_hint"] == "3 пройденных этапа цели"
    assert "sakura" in by_theme["sakura-alley"]["flowers"]
    locked = by_theme["sakura-alley"]["id"]
    assert client.get(f"{API}/worlds/{locked}", headers=headers_a).status_code == 403


def test_world_opens_after_two_bouquets(client, db, user_a, headers_a, reference):
    add_bouquets(db, user_a, 2)
    worlds = {w["theme"]: w for w in client.get(f"{API}/worlds/", headers=headers_a).json()}
    assert worlds["sakura-alley"]["unlocked"] is True
    codes = {a["code"] for a in client.get(f"{API}/achievements/", headers=headers_a).json()
             if a["earned_at"]}  # fmt: skip
    assert "first-bouquet" in codes


def test_place_decor_rules(client, db, user_a, user_b, headers_a, reference):
    """§7 test 5: not from the inventory → 404; into a closed world → 403."""
    mine = give_decor(db, user_a, "gamepad")
    other = give_decor(db, user_b, "penguin")
    garden_id, alley_id = world_id(db, "my-garden"), world_id(db, "sakura-alley")
    client.get(f"{API}/worlds/", headers=headers_a)  # opens «Мой сад»
    body = {"world_id": garden_id, "pos_x": 30, "pos_y": 60}
    assert (
        client.patch(f"{API}/decor/{other.id}/place", json=body, headers=headers_a).status_code
        == 404
    )
    assert (
        client.patch(f"{API}/decor/999999/place", json=body, headers=headers_a).status_code == 404
    )
    closed = {"world_id": alley_id, "pos_x": 30, "pos_y": 60}
    assert (
        client.patch(f"{API}/decor/{mine.id}/place", json=closed, headers=headers_a).status_code
        == 403
    )

    placed = client.patch(f"{API}/decor/{mine.id}/place", json=body, headers=headers_a).json()
    assert placed["is_placed"] is True and (placed["pos_x"], placed["pos_y"]) == (30, 60)
    world = client.get(f"{API}/worlds/{garden_id}", headers=headers_a).json()
    assert [d["decor"]["code"] for d in world["decors"]] == ["gamepad"]
    bad = {"world_id": garden_id, "pos_x": 130, "pos_y": 0}
    assert (
        client.patch(f"{API}/decor/{mine.id}/place", json=bad, headers=headers_a).status_code == 422
    )
    removed = client.post(f"{API}/decor/{mine.id}/remove", headers=headers_a).json()
    assert removed["is_placed"] is False and removed["world_id"] is None
    inventory = client.get(f"{API}/decor/inventory", headers=headers_a).json()
    assert [i["decor"]["code"] for i in inventory] == ["gamepad"]


def test_memory_corner(client, db, user_a, user_b, headers_a, reference):
    shell = give_decor(db, user_a, "pearl-shell")
    plain = give_decor(db, user_a, "gamepad")
    mine = JournalEntry(user_id=user_a.id, title="Выпускной", text="", date=date(2026, 6, 20))
    other = JournalEntry(user_id=user_b.id, title="Чужое", text="", date=date(2026, 6, 20))
    db.add_all([mine, other])
    db.commit()
    url = f"{API}/decor/{shell.id}/memories"
    linked = client.post(url, json={"entry_id": mine.id}, headers=headers_a).json()
    assert [m["title"] for m in linked["memories"]] == ["Выпускной"]
    client.post(url, json={"entry_id": mine.id}, headers=headers_a)  # no duplicate
    assert len(client.get(f"{API}/decor/inventory", headers=headers_a).json()[0]["memories"]) == 1
    assert client.post(url, json={"entry_id": other.id}, headers=headers_a).status_code == 400
    plain_url = f"{API}/decor/{plain.id}/memories"
    assert client.post(plain_url, json={"entry_id": mine.id}, headers=headers_a).status_code == 400
    unlinked = client.delete(f"{url}?entry_id={mine.id}", headers=headers_a).json()
    assert unlinked["memories"] == []


def test_achievement_given_once_with_reward(client, db, user_a, headers_a, reference):
    for i in range(10):
        client.post(f"{API}/journal/", json={"title": f"Запись {i}", "date": "2026-05-01"},
                    headers=headers_a)  # fmt: skip
    earned = db.scalars(select(Achievement.code).join(UserAchievement).where(
        UserAchievement.user_id == user_a.id)).all()  # fmt: skip
    assert "journal-10" in earned
    client.post(f"{API}/journal/", json={"title": "Ещё", "date": "2026-05-02"}, headers=headers_a)
    assert achievements.check(db, user_a) == []
    shells = db.scalars(select(UserDecor).join(Decor).where(
        UserDecor.user_id == user_a.id, Decor.code == "pearl-shell")).all()  # fmt: skip
    assert len(shells) == 1 and shells[0].source == "achievement:journal-10"


def earned_codes(db, user) -> set[str]:
    return set(db.scalars(select(Achievement.code).join(UserAchievement).where(
        UserAchievement.user_id == user.id)))  # fmt: skip


def decor_sources(db, user, code: str) -> list[str]:
    return list(db.scalars(select(UserDecor.source).join(Decor).where(
        UserDecor.user_id == user.id, Decor.code == code)))  # fmt: skip


def test_first_photo_gives_photo_frame(client, db, user_a, headers_a, reference):
    """§3.18: the first diary entry with a photo → «Первое фото в дневнике» + photo frame."""
    from tests.test_auth import PNG_1PX

    entry = client.post(f"{API}/journal/", json={"title": "Парк"}, headers=headers_a).json()
    assert "first-photo" not in earned_codes(db, user_a)
    url = f"{API}/journal/{entry['id']}/photos"
    for _ in range(2):  # the second photo gives nothing new
        files = {"photo": ("p.png", PNG_1PX, "image/png")}
        assert client.post(url, files=files, headers=headers_a).status_code == 201
    db.expire_all()
    assert "first-photo" in earned_codes(db, user_a)
    assert decor_sources(db, user_a, "photo-frame") == ["achievement:first-photo"]


def test_thirty_entries_give_memory_tree(db, user_a, reference):
    """Continues pearl-shell (10) and opal-shell (20): 30 entries → the Memory Tree."""
    db.add_all(JournalEntry(user_id=user_a.id, title=f"{i}", text="", date=date(2026, 5, 1))
               for i in range(29))  # fmt: skip
    db.commit()
    assert "journal-30" not in {r["code"] for r in achievements.check(db, user_a)}
    db.add(JournalEntry(user_id=user_a.id, title="30", text="", date=date(2026, 5, 2)))
    db.commit()
    assert "journal-30" in {r["code"] for r in achievements.check(db, user_a)}
    assert decor_sources(db, user_a, "memory-tree") == ["achievement:journal-30"]


def test_memory_decor_reference(db, reference):
    kinds = dict(db.execute(select(Decor.code, Decor.kind).where(
        Decor.code.in_(["photo-frame", "memory-tree"]))).all())  # fmt: skip
    assert {code: kind.value for code, kind in kinds.items()} == {
        "photo-frame": "memory", "memory-tree": "memory"}  # fmt: skip
    rules = dict(db.execute(select(Achievement.code, Achievement.rule).where(
        Achievement.code.in_(["first-photo", "journal-30"]))).all())  # fmt: skip
    assert rules == {"first-photo": {"metric": "journal_photo_entries", "count": 1},
                     "journal-30": {"metric": "journal_entries", "count": 30}}  # fmt: skip


def test_client_cannot_award_itself(client, headers_a, reference):
    assert client.post(f"{API}/achievements/", json={"code": "first-goal"},
                       headers=headers_a).status_code == 405  # fmt: skip


def test_seasonal_achievement_only_in_its_season(db, user_a, reference, monkeypatch):
    add_bouquets(db, user_a, 1)
    monkeypatch.setattr(achievements, "local_today", lambda: date(2026, 7, 1))
    assert "winter-bouquet" not in {r["code"] for r in achievements.check(db, user_a)}
    monkeypatch.setattr(achievements, "local_today", lambda: date(2026, 1, 10))
    assert "winter-bouquet" in {r["code"] for r in achievements.check(db, user_a)}


def test_comeback_achievement_after_break(client, db, user_a, headers_a, reference):
    user_a.profile.last_active_at = datetime.now(UTC) - timedelta(days=30)
    db.commit()
    client.post(f"{API}/reset/dismiss", headers=headers_a)
    codes = [a["code"] for a in client.get(f"{API}/achievements/", headers=headers_a).json()
             if a["earned_at"]]  # fmt: skip
    assert "comeback" in codes
    inventory = client.get(f"{API}/decor/inventory", headers=headers_a).json()
    assert "penguin" in [i["decor"]["code"] for i in inventory]


def test_reset_keeps_decor_and_achievements(client, db, user_a, headers_a, reference):
    """§7 test 13 (decor and achievements part)."""
    add_bouquets(db, user_a, 2)
    item = give_decor(db, user_a, "gamepad")
    client.get(f"{API}/worlds/", headers=headers_a)
    client.patch(f"{API}/decor/{item.id}/place", json={"world_id": world_id(db, "my-garden")},
                 headers=headers_a)  # fmt: skip
    before = client.get(f"{API}/garden/progress", headers=headers_a).json()
    plan = make_plan(db, user_a, 2020, 3)
    from tests.factories import make_task

    tasks = [make_task(db, user_a, plan).id for _ in range(3)]
    client.post(
        f"{API}/reset/tasks", json={"action": "delete", "task_ids": tasks}, headers=headers_a
    )
    client.post(f"{API}/reset/dismiss", headers=headers_a)
    after = client.get(f"{API}/garden/progress", headers=headers_a).json()
    for key in ("bouquets", "decor_owned", "achievements_earned", "worlds_open"):
        assert after[key] >= before[key], key
    assert client.get(f"{API}/decor/inventory", headers=headers_a).json()[0]["is_placed"] is True


def test_garden_progress_counters(client, db, user_a, headers_a, reference):
    add_bouquets(db, user_a, 3, stage="bloom")
    db.add(JournalEntry(user_id=user_a.id, title="Запись", text="", date=date(2026, 5, 1)))
    db.commit()
    body = client.get(f"{API}/garden/progress", headers=headers_a).json()
    assert body["bouquets"] == 3 and body["bouquets_by_stage"]["bloom"] == 3
    assert body["worlds_total"] == 4 and body["worlds_open"] == 2
    assert body["decor_total"] == 12
    assert body["journal_entries"] == 1
    assert body["achievements_total"] == 17 and body["achievements_earned"] >= 2
    assert body["milestones_done"] == 0
    assert body["territories_total"] == 5 and body["secrets_total"] == 2


SEASONS = [(1, "winter", "orchid"), (4, "spring", "sakura"), (7, "summer", "lily-pink"),
           (10, "autumn", "cosmos")]  # fmt: skip


@pytest.mark.parametrize(("month", "name", "flower"), SEASONS)
def test_current_season(client, headers_a, reference, monkeypatch, month, name, flower):
    from app.services import worlds

    monkeypatch.setattr(worlds, "local_today", lambda: date(2026, month, 5))
    body = client.get(f"{API}/seasons/current", headers=headers_a).json()
    assert (body["name"], body["flower"]) == (name, flower)
    assert body["collections"] and body["collections"][0]["decors"]


def test_bouquet_history_is_not_reduced_by_checks(db, user_a, reference):
    add_bouquets(db, user_a, 2, stage="bloom")
    achievements.check(db, user_a)
    stages = db.scalars(select(MonthPlan.final_stage).where(MonthPlan.user_id == user_a.id)).all()
    assert stages == ["bloom", "bloom"]
