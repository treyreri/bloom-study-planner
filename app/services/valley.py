"""
Starlight Valley (spec §3.24): territories open by the activity streak, secrets, creatures,
interactive objects and decorations. One service for every game world: unlock rules are JSON
(`{"type": "activity_streak", "days": 30}`) and a new rule type is one entry in RULES.
"""

import math
from collections.abc import Callable

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.valley import (
    GameWorld,
    ObjectKind,
    Territory,
    UserTerritory,
    UserWorldObject,
    WorldObject,
)
from app.models.worlds import UserDecor
from app.services import activity, events, worlds
from app.services.achievements import METRIC_LABELS, METRICS, plural

DAYS = ("день", "дня", "дней")


class Context:
    def __init__(self, db: Session, user: User) -> None:
        self.db, self.user = db, user
        self._streak: int | None = None

    @property
    def streak(self) -> int:
        if self._streak is None:
            self._streak = activity.current_streak(self.db, self.user)
        return self._streak


RULES: dict[str, Callable[[dict, Context], bool]] = {
    "activity_streak": lambda rule, ctx: ctx.streak >= int(rule.get("days", 0)),
}


def rule_met(rule: dict, ctx: Context) -> bool:
    if not rule:
        return True
    handler = RULES.get(rule.get("type", ""))
    return bool(handler and handler(rule, ctx))


def threshold(rule: dict) -> int | None:
    return int(rule["days"]) if rule.get("type") == "activity_streak" else None


def opened_ids(db: Session, user: User) -> set[int]:
    return set(
        db.scalars(select(UserTerritory.territory_id).where(UserTerritory.user_id == user.id))
    )


def check_unlocks(db: Session, user: User) -> list[dict]:
    """Open every territory whose rule is met now. Opened territories never close again."""
    ctx = Context(db, user)
    opened = opened_ids(db, user)
    rewards = []
    territories = db.scalars(select(Territory).join(GameWorld).where(GameWorld.is_active)
                             .order_by(Territory.order, Territory.id))  # fmt: skip
    for territory in territories:
        if territory.id not in opened and rule_met(territory.unlock_rule, ctx):
            db.add(UserTerritory(user_id=user.id, territory_id=territory.id,
                                 streak_at_unlock=ctx.streak))  # fmt: skip
            rewards.append({"type": "territory", "code": territory.code, "title": territory.title})
    if rewards:
        db.commit()
    return rewards


def _on_event(db: Session, user: User, event: str) -> list[dict]:
    if event not in events.ACTIVITY_EVENTS:
        return []
    activity.record(db, user, event)
    return check_unlocks(db, user)


events.register(_on_event, first=True)


# ---- reading ------------------------------------------------------------------------------


def _next_territory(db: Session, user: User, streak: int) -> dict | None:
    opened = opened_ids(db, user)
    candidates = []
    for t in db.scalars(select(Territory).join(GameWorld).where(GameWorld.is_active)):
        days = threshold(t.unlock_rule)
        if t.id not in opened and days is not None:
            candidates.append((days, t.order, t))
    if not candidates:
        return None
    days, _, t = min(candidates, key=lambda c: (c[0], c[1]))
    return {"id": t.id, "code": t.code, "title": t.title, "threshold": days,
            "days_left": max(0, days - streak)}  # fmt: skip


def streak_info(db: Session, user: User) -> dict:
    current, best = activity.streaks(db, user)
    opened = opened_ids(db, user)
    total = db.scalar(select(func.count(Territory.id))) or 0
    return {
        "current": current, "best": best, "days_this_month": activity.days_in_month(db, user),
        "valley_open": bool(opened), "territories_open": len(opened), "territories_total": total,
        "next": _next_territory(db, user, current),
    }  # fmt: skip


def hint(t: Territory, streak: int) -> tuple[int | None, int | None, str]:
    days = threshold(t.unlock_rule)
    if days is None:
        return None, None, "Откроется позже"
    left = max(0, days - streak)
    return days, left, f"Ещё {left} {plural(left, DAYS)} — и откроется {t.title} 🌟"


def list_game_worlds(db: Session, user: User) -> list[dict]:
    opened = opened_ids(db, user)
    result = []
    for w in db.scalars(select(GameWorld).where(GameWorld.is_active).order_by(GameWorld.order)):
        ids = {t.id for t in w.territories}
        result.append({
            "id": w.id, "code": w.code, "title": w.title, "description": w.description,
            "background": w.background, "unlocked": bool(ids & opened),
            "territories_open": len(ids & opened), "territories_total": len(ids),
        })  # fmt: skip
    return result


def world_map(db: Session, user: User, world_id: int) -> dict:
    world = db.get(GameWorld, world_id)
    if world is None or not world.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Не найдено.")
    opened = opened_ids(db, user)
    streak = activity.current_streak(db, user)
    territories = []
    for t in world.territories:
        days, left, note = hint(t, streak)
        is_open = t.id in opened
        territories.append({
            "id": t.id, "code": t.code, "title": t.title,
            "description": t.description if is_open else "",
            "background": t.background if is_open else "", "map_x": t.map_x, "map_y": t.map_y,
            "unlocked": is_open, "threshold": days, "days_left": None if is_open else left,
            "hint": None if is_open else note,
            "aria_label": t.title if is_open else f"{t.title} — откроется на {days}-м дне streak",
        })  # fmt: skip
    return {"id": world.id, "code": world.code, "title": world.title,
            "description": world.description, "streak": streak,
            "unlocked": bool(opened & {t.id for t in world.territories}),
            "territories": territories}  # fmt: skip


def get_open_territory(db: Session, user: User, territory_id: int) -> Territory:
    territory = db.get(Territory, territory_id)
    if territory is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Не найдено.")
    if territory.id not in opened_ids(db, user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Эта территория ещё закрыта.")
    return territory


def _user_objects(db: Session, user: User, territory: Territory) -> dict[int, UserWorldObject]:
    ids = [o.id for o in territory.objects]
    if not ids:
        return {}
    rows = db.scalars(select(UserWorldObject).where(
        UserWorldObject.user_id == user.id, UserWorldObject.object_id.in_(ids)))  # fmt: skip
    return {r.object_id: r for r in rows}


def _object_read(o: WorldObject, mine: UserWorldObject | None) -> dict:
    return {"id": o.id, "code": o.code, "kind": o.kind, "title": o.title,
            "description": o.description, "image": o.image, "pos_x": o.pos_x, "pos_y": o.pos_y,
            "found": mine is not None, "state": (mine.state or {}) if mine else {},
            "reward": worlds.decor_read(o.reward_decor) if o.reward_decor else None}  # fmt: skip


def territory_detail(db: Session, user: User, territory_id: int) -> dict:
    """An open territory: visible objects and found secrets only (hidden ones are not sent)."""
    t = get_open_territory(db, user, territory_id)
    mine = _user_objects(db, user, t)
    objects = [_object_read(o, mine.get(o.id)) for o in t.objects
               if not o.is_hidden or o.id in mine]  # fmt: skip
    decors = db.scalars(
        select(UserDecor).where(UserDecor.user_id == user.id, UserDecor.territory_id == t.id,
                                UserDecor.is_placed)
        .order_by(UserDecor.id)
    ).unique().all()  # fmt: skip
    secrets_total = sum(1 for o in t.objects if o.kind is ObjectKind.secret)
    secrets_found = sum(1 for o in t.objects if o.kind is ObjectKind.secret and o.id in mine)
    return {"id": t.id, "code": t.code, "title": t.title, "description": t.description,
            "background": t.background, "world_id": t.world_id, "objects": objects,
            "decors": [worlds.user_decor_read(d) for d in decors],
            "secrets_found": secrets_found, "secrets_total": secrets_total}  # fmt: skip


def _give_decor(db: Session, user: User, obj: WorldObject) -> dict | None:
    if obj.reward_decor is None:
        return None
    db.add(UserDecor(user_id=user.id, decor_id=obj.reward_decor_id, source=f"valley:{obj.code}"))
    return {"type": "decor", "code": obj.reward_decor.code, "title": obj.reward_decor.title}


def explore(db: Session, user: User, territory_id: int, pos_x: int, pos_y: int) -> dict:
    """A click on the map: the server checks for a hidden object nearby and saves the find."""
    t = get_open_territory(db, user, territory_id)
    mine = _user_objects(db, user, t)
    near = [(math.hypot(o.pos_x - pos_x, o.pos_y - pos_y), o) for o in t.objects
            if o.is_hidden and o.id not in mine]  # fmt: skip
    near = [(d, o) for d, o in near if d <= o.hit_radius]
    if not near:
        return {"found": False, "object": None, "rewards": [], "message": "Здесь пока тихо."}
    _, obj = min(near, key=lambda pair: pair[0])
    found = UserWorldObject(user_id=user.id, object_id=obj.id, state={})
    db.add(found)
    rewards = [r for r in [_give_decor(db, user, obj)] if r]
    db.commit()
    rewards += events.emit(db, user, "valley_secret")  # achievements (not an activity event)
    return {"found": True, "object": _object_read(obj, found), "rewards": rewards,
            "message": f"Найден секрет: {obj.title}!"}  # fmt: skip


def interact(db: Session, user: User, territory_id: int, object_id: int) -> dict:
    t = get_open_territory(db, user, territory_id)
    obj = db.get(WorldObject, object_id)
    if obj is None or obj.territory_id != t.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Не найдено.")
    mine = _user_objects(db, user, t).get(obj.id)
    if obj.is_hidden and mine is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Не найдено.")
    if obj.kind is ObjectKind.decor_spot:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            detail="Сюда можно поставить декорацию из инвентаря.")  # fmt: skip
    first = mine is None
    if mine is None:
        mine = UserWorldObject(user_id=user.id, object_id=obj.id, state={})
        db.add(mine)
    state = dict(mine.state or {})
    state["times"] = int(state.get("times", 0)) + 1
    message = obj.description
    if obj.kind is ObjectKind.interactive:
        state["on"] = not state.get("on", False)
        if not state["on"]:
            message = "Снова тихо."
    rewards = []
    if first and obj.kind is not ObjectKind.secret:
        rewards = [r for r in [_give_decor(db, user, obj)] if r]
    mine.state = state
    db.commit()
    return {"object": _object_read(obj, mine), "state": state, "message": message,
            "rewards": rewards}  # fmt: skip


# ---- links to the garden (decor placement, Garden Progress) ---------------------------------


def _territory_check(db: Session, user: User, territory_id: int) -> None:
    get_open_territory(db, user, territory_id)


def _progress(db: Session, user: User) -> dict:
    opened = opened_ids(db, user)
    secrets = select(WorldObject.id).where(WorldObject.kind == ObjectKind.secret)
    found = db.scalar(select(func.count(UserWorldObject.id)).where(
        UserWorldObject.user_id == user.id, UserWorldObject.object_id.in_(secrets)))  # fmt: skip
    return {
        "territories_open": len(opened),
        "territories_total": db.scalar(select(func.count(Territory.id))) or 0,
        "secrets_found": found or 0,
        "secrets_total": db.scalar(select(func.count()).select_from(secrets.subquery())) or 0,
    }


def _secrets_found(db: Session, user: User) -> int:
    return _progress(db, user)["secrets_found"]


worlds.TERRITORY_CHECK.append(_territory_check)
worlds.PROGRESS_EXTRAS.append(_progress)
METRICS["activity_streak"] = activity.current_streak
METRICS["secrets_found"] = _secrets_found
METRIC_LABELS["activity_streak"] = ("день активности подряд", "дня активности подряд",
                                    "дней активности подряд")  # fmt: skip
METRIC_LABELS["secrets_found"] = ("найденный секрет", "найденных секрета", "найденных секретов")
