"""Flower of the month (spec §3.9, §7 tests 16–19)."""

from datetime import date

import pytest
from sqlalchemy import select

from app.models.garden import Flower
from app.models.planner import MonthPlan, Task
from app.services import garden
from tests.factories import make_plan, make_task

STAGE_CASES = [(0, "sprout"), (24, "sprout"), (25, "stem"), (49, "stem"), (50, "bud"),
               (79, "bud"), (80, "bloom"), (100, "bloom")]  # fmt: skip


def flower_id(db, code):
    return db.scalar(select(Flower.id).where(Flower.code == code))


# --- test 16 ------------------------------------------------------------------


@pytest.mark.parametrize(("percent", "stage"), STAGE_CASES)
def test_stage_for_percent(percent, stage):
    assert garden.stage_for_percent(percent) == stage


def test_just_under_a_boundary_stays_on_lower_stage():
    assert garden.stage_for_percent(79.99) == "bud"
    assert garden.stage_for_percent(24.5) == "sprout"


@pytest.mark.parametrize(("percent", "stage"), STAGE_CASES)
def test_garden_endpoint_returns_stage_and_sprite(client, db, reference, user_a, headers_a,
                                                  percent, stage):  # fmt: skip
    plan = make_plan(db, user_a, 2099, 4, flower_id=flower_id(db, "gerbera"))
    db.add_all(
        Task(user_id=user_a.id, month_plan_id=plan.id, title=f"t{i}", date=date(2099, 4, 1),
             is_done=i < percent)
        for i in range(100)
    )  # fmt: skip
    db.commit()

    body = client.get(f"/api/v1/months/{plan.id}/garden", headers=headers_a).json()
    assert body["percent"] == percent
    assert body["stage"] == stage
    assert body["flower"] == "gerbera"
    assert body["sprite"] == f"/static/img/flowers/gerbera/{stage}.svg"


def test_month_without_tasks_is_sprout(client, db, reference, user_a, headers_a):
    plan = make_plan(db, user_a, 2099, 4)
    body = client.get(f"/api/v1/months/{plan.id}/garden", headers=headers_a).json()
    assert (body["total"], body["percent"], body["stage"]) == (0, 0, "sprout")


# --- test 17 ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("month", "code"),
    [(12, "orchid"), (1, "orchid"), (2, "orchid"), (3, "sakura"), (5, "sakura"),
     (6, "lily-pink"), (8, "lily-pink"), (9, "cosmos"), (11, "cosmos")],
)  # fmt: skip
def test_season_flower(db, reference, month, code):
    assert garden.season_flower(db, month).code == code


def test_new_winter_month_gets_orchid(client, reference, headers_a):
    response = client.post(
        "/api/v1/months/", json={"year": 2099, "month": 12, "title": "Декабрь"}, headers=headers_a
    )
    plan_id = response.json()["id"]
    body = client.get(f"/api/v1/months/{plan_id}/garden", headers=headers_a).json()
    assert body["flower"] == "orchid"
    assert body["sprite"] == "/static/img/flowers/orchid/sprout.svg"


def test_garden_falls_back_to_season_flower_when_none_chosen(client, db, reference, user_a,
                                                             headers_a):  # fmt: skip
    plan = make_plan(db, user_a, 2099, 1)  # flower_id left empty
    body = client.get(f"/api/v1/months/{plan.id}/garden", headers=headers_a).json()
    assert body["flower"] == "orchid"


def test_chosen_flower_wins_over_season(client, db, reference, headers_a):
    cosmos = flower_id(db, "cosmos")
    payload = {"year": 2099, "month": 1, "title": "Январь", "flower_id": cosmos}
    plan = client.post("/api/v1/months/", json=payload, headers=headers_a).json()
    assert plan["flower_id"] == cosmos


def test_unknown_flower_is_400(client, reference, headers_a):
    payload = {"year": 2099, "month": 1, "title": "Январь", "flower_id": 9999}
    assert client.post("/api/v1/months/", json=payload, headers=headers_a).status_code == 400


# --- test 18 ------------------------------------------------------------------


def test_bouquet_keeps_the_flower_that_grew(db, reference, user_a):
    plan = make_plan(db, user_a, 2020, 10, flower_id=flower_id(db, "eustoma"))
    for i in range(5):
        make_task(db, user_a, plan, is_done=i < 4)  # 80%

    assert garden.lock_finished_months(db, user_a.id, today=date(2020, 11, 2)) == 1
    db.refresh(plan)
    assert plan.final_stage == "bloom"
    assert plan.flower.code == "eustoma"


def test_bouquet_without_chosen_flower_fixes_season_flower(db, reference, user_a):
    plan = make_plan(db, user_a, 2020, 7)
    garden.lock_finished_months(db, user_a.id, today=date(2020, 8, 1))
    db.refresh(plan)
    assert plan.flower.code == "lily-pink"
    assert plan.final_stage == "sprout"


def test_locked_bouquet_does_not_change(client, db, reference, user_a, headers_a):
    plan = make_plan(db, user_a, 2020, 3, flower_id=flower_id(db, "sakura"))
    task = make_task(db, user_a, plan)
    client.get("/api/v1/months/", headers=headers_a)  # listing locks ended months
    client.post(f"/api/v1/tasks/{task.id}/toggle", headers=headers_a)

    body = client.get(f"/api/v1/months/{plan.id}/garden", headers=headers_a).json()
    assert body["is_final"] is True
    assert body["stage"] == "sprout"
    assert body["flower"] == "sakura"
    change = client.patch(
        f"/api/v1/months/{plan.id}", json={"flower_id": flower_id(db, "cosmos")}, headers=headers_a
    )
    assert change.status_code == 400


def test_current_month_is_not_locked(db, reference, user_a):
    plan = make_plan(db, user_a, 2020, 11)
    assert garden.lock_finished_months(db, user_a.id, today=date(2020, 11, 30)) == 0
    assert db.get(MonthPlan, plan.id).final_stage is None


# --- test 19 ------------------------------------------------------------------


def test_flower_reference(db, reference):
    flowers = {f.code: f for f in db.scalars(select(Flower))}
    assert "lotus" not in flowers and "lily-dark" not in flowers
    assert set(flowers) == {"sakura", "blossom", "lily-pink", "orchid", "hydrangea",
                            "cosmos", "eustoma", "gerbera"}  # fmt: skip
    for code in ("cosmos", "eustoma", "gerbera"):
        for stage in ("sprout", "stem", "bud", "bloom"):
            assert flowers[code].sprite(stage) == f"/static/img/flowers/{code}/{stage}.svg"


def test_flowers_endpoint(client, reference, headers_a):
    body = client.get("/api/v1/flowers/", headers=headers_a).json()
    assert [f["code"] for f in body][:2] == ["sakura", "blossom"]
    assert next(f for f in body if f["code"] == "orchid")["season"] == "winter"


def test_reference_loader_does_not_duplicate(db, reference):
    from scripts.seed_demo import load_reference

    load_reference(db)
    assert len(db.scalars(select(Flower)).all()) == 8
