"""Activity streak and Starlight Valley (§3.24, §5.9), §7 tests 20–25."""

from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.core.timeutils import local_today
from app.models.valley import ActivityDay, ActivityEvent, Territory, UserTerritory, WorldObject
from app.models.worlds import Decor, UserDecor
from app.services import activity, valley
from tests.conftest import PASSWORD
from tests.factories import make_plan, make_task

API = "/api/v1"
THRESHOLDS = {"first-arrival": 30, "whispering-garden": 45, "moonlit-observatory": 60,
              "starlight-bridge": 75, "hidden-sanctuary": 90}  # fmt: skip


def add_days(db, user, n, end_ago=0):
    """n consecutive activity days ending `end_ago` days before today."""
    today = local_today()
    for i in range(n):
        db.add(ActivityDay(user_id=user.id, date=today - timedelta(days=end_ago + i),
                           first_event=ActivityEvent.task))  # fmt: skip
    db.commit()


def territory(db, code):
    return db.scalar(select(Territory).where(Territory.code == code))


def obj(db, territory_code, code):
    t = territory(db, territory_code)
    return db.scalar(select(WorldObject).where(WorldObject.territory_id == t.id,
                                               WorldObject.code == code))  # fmt: skip


def opened_codes(db, user):
    rows = db.scalars(select(Territory.code).join(UserTerritory)
                      .where(UserTerritory.user_id == user.id))  # fmt: skip
    return set(rows)


def day_count(db, user):
    db.expire_all()
    return db.scalar(select(func.count(ActivityDay.id)).where(ActivityDay.user_id == user.id))


def open_valley(db, user, days=47):
    add_days(db, user, days)
    valley.check_unlocks(db, user)


# ---- 20: only meaningful actions create an ActivityDay ---------------------------------------


def test_visits_and_valley_actions_do_not_count(client, db, user_a, headers_a, reference):
    open_valley(db, user_a, 0)
    db.add(UserTerritory(user_id=user_a.id, territory_id=territory(db, "first-arrival").id))
    db.commit()
    client.post(f"{API}/auth/login", data={"username": "alice", "password": PASSWORD})
    for path in ("/today/", "/valley/", "/garden/"):
        assert client.get(path).status_code == 200
    first = territory(db, "first-arrival")
    for path in ("dashboard", "activity/streak", "game-worlds/", f"territories/{first.id}"):
        assert client.get(f"{API}/{path}", headers=headers_a).status_code == 200
    client.post(f"{API}/territories/{first.id}/explore", json={"pos_x": 1, "pos_y": 1},
                headers=headers_a)  # fmt: skip
    penguin = obj(db, "first-arrival", "penguin")
    url = f"{API}/territories/{first.id}/objects/{penguin.id}/interact"
    assert client.post(url, headers=headers_a).status_code == 200
    plan = make_plan(db, user_a, local_today().year, local_today().month)
    client.post(
        f"{API}/tasks/",
        json={
            "title": "Без выполнения",
            "month_plan_id": plan.id,
            "date": local_today().isoformat(),
        },
        headers=headers_a,
    )
    assert day_count(db, user_a) == 0


def test_task_done_counts_once_a_day_and_undo_keeps_it(client, db, user_a, headers_a, reference):
    plan = make_plan(db, user_a, local_today().year, local_today().month)
    task = make_task(db, user_a, plan)
    other = make_task(db, user_a, plan)
    client.post(f"{API}/tasks/{task.id}/toggle", headers=headers_a)
    assert day_count(db, user_a) == 1
    client.post(f"{API}/tasks/{task.id}/toggle", headers=headers_a)  # undo: the day stays
    client.post(f"{API}/tasks/{other.id}/toggle", headers=headers_a)
    assert day_count(db, user_a) == 1
    row = db.scalar(select(ActivityDay).where(ActivityDay.user_id == user_a.id))
    assert row.date == local_today() and row.first_event is ActivityEvent.task


def test_habit_check_counts(client, db, user_a, headers_a, reference):
    habit = client.post(f"{API}/habits/", json={"title": "Вода"}, headers=headers_a).json()
    client.post(f"{API}/habits/{habit['id']}/check", headers=headers_a)
    assert day_count(db, user_a) == 1


def test_record_ignores_other_events(db, user_a):
    assert activity.record(db, user_a, "wish") is False
    assert activity.record(db, user_a, "habit") is True
    assert activity.record(db, user_a, "task") is False  # same day
    assert day_count(db, user_a) == 1


# ---- 21: streak ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("days_ago", "current", "best"),
    [
        ([], 0, 0),
        ([0, 1, 2], 3, 3),
        ([1, 2, 3], 3, 3),  # no activity today yet: the streak still counts
        ([2, 3, 4], 0, 3),  # yesterday missed: streak is over
        ([0, 1, 3, 4, 5, 6], 2, 4),  # a gap breaks it, the best run is kept
        ([0, 2, 3], 1, 2),
    ],
)
def test_streak(db, user_a, days_ago, current, best):
    today = local_today()
    for n in days_ago:
        db.add(ActivityDay(user_id=user_a.id, date=today - timedelta(days=n),
                           first_event=ActivityEvent.habit))  # fmt: skip
    db.commit()
    assert activity.streaks(db, user_a) == (current, best)


def test_future_days_do_not_count(db, user_a):
    add_days(db, user_a, 2)
    db.add(ActivityDay(user_id=user_a.id, date=local_today() + timedelta(days=1),
                       first_event=ActivityEvent.task))  # fmt: skip
    db.commit()
    assert activity.current_streak(db, user_a) == 2


def test_streak_endpoint(client, db, user_a, headers_a, reference):
    open_valley(db, user_a, 47)
    data = client.get(f"{API}/activity/streak", headers=headers_a).json()
    assert data["current"] == 47 and data["best"] == 47 and data["valley_open"] is True
    assert data["territories_open"] == 2 and data["territories_total"] == 5
    assert data["next"]["code"] == "moonlit-observatory" and data["next"]["days_left"] == 13
    assert local_today().isoformat() in data["days_this_month"]


# ---- 22: thresholds -------------------------------------------------------------------------


@pytest.mark.parametrize(("code", "days"), list(THRESHOLDS.items()))
@pytest.mark.parametrize("delta", [-1, 0])
def test_territory_opens_exactly_at_threshold(db, user_a, reference, code, days, delta):
    add_days(db, user_a, days + delta)
    valley.check_unlocks(db, user_a)
    assert (code in opened_codes(db, user_a)) is (delta == 0)


def test_unlock_happens_after_the_activity_of_the_day(client, db, user_a, headers_a, reference):
    add_days(db, user_a, 29, end_ago=1)
    plan = make_plan(db, user_a, local_today().year, local_today().month)
    task = make_task(db, user_a, plan)
    assert opened_codes(db, user_a) == set()
    client.post(f"{API}/tasks/{task.id}/toggle", headers=headers_a)
    db.expire_all()
    assert opened_codes(db, user_a) == {"first-arrival"}
    row = db.scalar(select(UserTerritory).where(UserTerritory.user_id == user_a.id))
    assert row.streak_at_unlock == 30
    worlds = client.get(f"{API}/game-worlds/", headers=headers_a).json()
    assert worlds[0]["unlocked"] is True and worlds[0]["territories_open"] == 1


def test_map_shows_silhouettes_with_threshold(client, db, user_a, headers_a, reference):
    open_valley(db, user_a, 47)
    world = client.get(f"{API}/game-worlds/", headers=headers_a).json()[0]
    data = client.get(f"{API}/game-worlds/{world['id']}", headers=headers_a).json()
    by_code = {t["code"]: t for t in data["territories"]}
    obs = by_code["moonlit-observatory"]
    assert obs["unlocked"] is False and obs["threshold"] == 60 and obs["days_left"] == 13
    assert obs["background"] == "" and obs["description"] == ""
    assert obs["aria_label"] == "Moonlit Observatory — откроется на 60-м дне streak"
    assert obs["hint"] == "Ещё 13 дней — и откроется Moonlit Observatory 🌟"
    assert by_code["first-arrival"]["unlocked"] is True and by_code["first-arrival"]["background"]


# ---- 23: after a break -----------------------------------------------------------------------


def test_break_keeps_everything_and_new_streak_opens_next(client, db, user_a, headers_a, reference):
    open_valley(db, user_a, 47)
    garden = territory(db, "whispering-garden")
    secret = obj(db, "whispering-garden", "secret-star")
    found = client.post(
        f"{API}/territories/{garden.id}/explore",
        json={"pos_x": secret.pos_x, "pos_y": secret.pos_y},
        headers=headers_a,
    )
    assert found.json()["found"] is True
    jar = db.scalar(
        select(UserDecor)
        .join(Decor)
        .where(UserDecor.user_id == user_a.id, Decor.code == "star-jar")
    )
    body = {"territory_id": garden.id, "pos_x": 40, "pos_y": 50}
    assert (
        client.patch(f"{API}/decor/{jar.id}/place", json=body, headers=headers_a).status_code == 200
    )

    # the old streak moves 120 days back: a long break
    db.execute(
        ActivityDay.__table__.update()
        .where(ActivityDay.user_id == user_a.id)
        .values(date=ActivityDay.date - 120)
    )
    db.commit()
    assert activity.current_streak(db, user_a) == 0
    valley.check_unlocks(db, user_a)
    assert opened_codes(db, user_a) == {"first-arrival", "whispering-garden"}
    detail = client.get(f"{API}/territories/{garden.id}", headers=headers_a).json()
    assert [o["code"] for o in detail["objects"] if o["kind"] == "secret"] == ["secret-star"]
    assert [d["decor"]["code"] for d in detail["decors"]] == ["star-jar"]
    streak = client.get(f"{API}/activity/streak", headers=headers_a).json()
    assert streak["best"] == 47 and streak["next"]["days_left"] == 60

    add_days(db, user_a, 59)  # new streak of 59 days: the observatory (60) is still closed
    valley.check_unlocks(db, user_a)
    assert "moonlit-observatory" not in opened_codes(db, user_a)
    add_days(db, user_a, 1, end_ago=59)  # day 60 of the new streak
    valley.check_unlocks(db, user_a)
    assert "moonlit-observatory" in opened_codes(db, user_a)
    assert "starlight-bridge" not in opened_codes(db, user_a)


# ---- 24: closed territories and hidden objects -----------------------------------------------


def test_locked_territory_is_403_everywhere(client, db, user_a, headers_a, reference):
    open_valley(db, user_a, 47)
    obs = territory(db, "moonlit-observatory")
    telescope = obj(db, "moonlit-observatory", "telescope")
    assert client.get(f"{API}/territories/{obs.id}", headers=headers_a).status_code == 403
    explore = client.post(f"{API}/territories/{obs.id}/explore", json={"pos_x": 50, "pos_y": 50},
                          headers=headers_a)  # fmt: skip
    assert explore.status_code == 403
    url = f"{API}/territories/{obs.id}/objects/{telescope.id}/interact"
    assert client.post(url, headers=headers_a).status_code == 403
    decor = db.scalar(select(Decor).where(Decor.code == "dolphin"))
    item = UserDecor(user_id=user_a.id, decor_id=decor.id, source="test")
    db.add(item)
    db.commit()
    placed = client.patch(
        f"{API}/decor/{item.id}/place",
        json={"territory_id": obs.id, "pos_x": 10, "pos_y": 10},
        headers=headers_a,
    )
    assert placed.status_code == 403
    db.refresh(item)
    assert item.is_placed is False and item.territory_id is None
    assert client.get(f"{API}/territories/999999", headers=headers_a).status_code == 404


def test_hidden_objects_are_not_in_the_api_until_found(client, db, user_a, headers_a, reference):
    open_valley(db, user_a, 47)
    garden = territory(db, "whispering-garden")
    secret = obj(db, "whispering-garden", "secret-star")
    detail = client.get(f"{API}/territories/{garden.id}", headers=headers_a).json()
    assert "secret-star" not in [o["code"] for o in detail["objects"]]
    assert detail["secrets_found"] == 0 and detail["secrets_total"] == 1
    url = f"{API}/territories/{garden.id}/objects/{secret.id}/interact"
    assert client.post(url, headers=headers_a).status_code == 404  # not by id
    miss = client.post(f"{API}/territories/{garden.id}/explore", json={"pos_x": 5, "pos_y": 5},
                       headers=headers_a).json()  # fmt: skip
    assert miss["found"] is False and miss["object"] is None
    hit = client.post(f"{API}/territories/{garden.id}/explore",
                      json={"pos_x": secret.pos_x + 3, "pos_y": secret.pos_y - 2},
                      headers=headers_a).json()  # fmt: skip
    assert hit["found"] is True and hit["object"]["code"] == "secret-star"
    assert any(r["code"] == "first-secret" and r["decor"] == "Звёздная баночка"
               for r in hit["rewards"])  # fmt: skip
    detail = client.get(f"{API}/territories/{garden.id}", headers=headers_a).json()
    assert "secret-star" in [o["code"] for o in detail["objects"]]
    assert detail["secrets_found"] == 1
    again = client.post(
        f"{API}/territories/{garden.id}/explore",
        json={"pos_x": secret.pos_x, "pos_y": secret.pos_y},
        headers=headers_a,
    )
    assert again.json()["found"] is False  # a secret is found once
    progress = client.get(f"{API}/garden/progress", headers=headers_a).json()
    assert progress["secrets_found"] == 1 and progress["territories_open"] == 2


def test_sanctuary_secret_gives_crystal_heart(client, db, user_a, headers_a, reference):
    open_valley(db, user_a, 90)
    sanctuary = territory(db, "hidden-sanctuary")
    secret = obj(db, "hidden-sanctuary", "secret-crystal")
    hit = client.post(
        f"{API}/territories/{sanctuary.id}/explore",
        json={"pos_x": secret.pos_x, "pos_y": secret.pos_y},
        headers=headers_a,
    ).json()
    assert {"type": "decor", "code": "crystal-heart", "title": "Кристальное сердце",
            "decor": None} in hit["rewards"]  # fmt: skip
    codes = [
        i["decor"]["code"] for i in client.get(f"{API}/decor/inventory", headers=headers_a).json()
    ]
    assert "crystal-heart" in codes and "star-jar" in codes


def test_interactive_state_is_saved_and_creatures_reply(client, db, user_a, headers_a, reference):
    open_valley(db, user_a, 47)
    garden = territory(db, "whispering-garden")
    flower = obj(db, "whispering-garden", "glow-flower")
    whale = obj(db, "whispering-garden", "cloud-whale")
    url = f"{API}/territories/{garden.id}/objects"
    first = client.post(f"{url}/{flower.id}/interact", headers=headers_a).json()
    assert first["state"]["on"] is True and "шепчет" in first["message"]
    second = client.post(f"{url}/{flower.id}/interact", headers=headers_a).json()
    assert second["state"] == {"on": False, "times": 2}
    whale_reply = client.post(f"{url}/{whale.id}/interact", headers=headers_a).json()
    assert whale_reply["message"] == whale.description
    detail = client.get(f"{API}/territories/{garden.id}", headers=headers_a).json()
    saved = next(o for o in detail["objects"] if o["code"] == "glow-flower")
    assert saved["state"] == {"on": False, "times": 2}


def test_decor_spot_is_not_interactive(client, db, user_a, headers_a, reference):
    open_valley(db, user_a, 30)
    first = territory(db, "first-arrival")
    spot = obj(db, "first-arrival", "glow-flower")
    url = f"{API}/territories/{first.id}/objects/{spot.id}/interact"
    assert client.post(url, headers=headers_a).status_code == 400


def test_object_of_another_territory_is_404(client, db, user_a, headers_a, reference):
    open_valley(db, user_a, 47)
    first = territory(db, "first-arrival")
    whale = obj(db, "whispering-garden", "cloud-whale")
    url = f"{API}/territories/{first.id}/objects/{whale.id}/interact"
    assert client.post(url, headers=headers_a).status_code == 404


def test_decor_in_world_and_territory_is_rejected(client, db, user_a, headers_a, reference):
    open_valley(db, user_a, 30)
    decor = db.scalar(select(Decor).where(Decor.code == "dolphin"))
    item = UserDecor(user_id=user_a.id, decor_id=decor.id, source="test")
    db.add(item)
    db.commit()
    first = territory(db, "first-arrival")
    body = {"territory_id": first.id, "world_id": 1, "pos_x": 1, "pos_y": 1}
    assert (
        client.patch(f"{API}/decor/{item.id}/place", json=body, headers=headers_a).status_code
        == 400
    )
    body.pop("world_id")
    ok = client.patch(f"{API}/decor/{item.id}/place", json=body, headers=headers_a)
    assert ok.status_code == 200 and ok.json()["territory_id"] == first.id


# ---- 25: users don't see each other's valley -----------------------------------------------


def test_user_b_does_not_see_valley_of_user_a(client, db, user_a, user_b, headers_a, headers_b,
                                              reference):  # fmt: skip
    open_valley(db, user_a, 47)
    garden = territory(db, "whispering-garden")
    secret = obj(db, "whispering-garden", "secret-star")
    client.post(f"{API}/territories/{garden.id}/explore",
                json={"pos_x": secret.pos_x, "pos_y": secret.pos_y}, headers=headers_a)  # fmt: skip
    jar = db.scalar(select(UserDecor).join(Decor).where(UserDecor.user_id == user_a.id,
                                                       Decor.code == "star-jar"))  # fmt: skip
    client.patch(
        f"{API}/decor/{jar.id}/place",
        json={"territory_id": garden.id, "pos_x": 40, "pos_y": 50},
        headers=headers_a,
    )

    streak = client.get(f"{API}/activity/streak", headers=headers_b).json()
    assert streak["current"] == 0 and streak["territories_open"] == 0
    assert client.get(f"{API}/territories/{garden.id}", headers=headers_b).status_code == 403
    assert client.get(f"{API}/decor/inventory", headers=headers_b).json() == []
    moved = client.patch(
        f"{API}/decor/{jar.id}/place",
        json={"territory_id": garden.id, "pos_x": 1, "pos_y": 1},
        headers=headers_b,
    )
    assert moved.status_code == 404
    progress = client.get(f"{API}/garden/progress", headers=headers_b).json()
    assert progress["secrets_found"] == 0 and progress["territories_open"] == 0
    world = client.get(f"{API}/game-worlds/", headers=headers_b).json()[0]
    assert world["unlocked"] is False
    # and B's own map has no data of A
    data = client.get(f"{API}/game-worlds/{world['id']}", headers=headers_b).json()
    assert all(not t["unlocked"] for t in data["territories"])
