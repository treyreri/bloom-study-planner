"""Garden worlds, decor inventory and placement, Memory Corner, Garden Progress, seasons."""

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.timeutils import local_today
from app.models.achievements import Achievement, UserAchievement
from app.models.garden import Flower, Season
from app.models.goals import Goal, Milestone, MilestoneStatus
from app.models.journal import JournalEntry
from app.models.planner import MonthPlan
from app.models.user import User
from app.models.worlds import (
    Decor,
    DecorKind,
    GardenWorld,
    MemoryLink,
    SeasonCollection,
    UserDecor,
    UserWorld,
)
from app.schemas.worlds import DecorPlace
from app.services import achievements, garden
from app.services.common import check_related

SEASON_LABELS = {"winter": "Зима", "spring": "Весна", "summer": "Лето", "autumn": "Осень"}

# extra Garden Progress counters added by later stages (Starlight Valley): fn(db, user) -> dict
PROGRESS_EXTRAS: list = []
# placing on a territory (stage 10): fn(db, user, territory_id) raises if it is not open
TERRITORY_CHECK: list = []


def refresh(db: Session, user: User) -> None:
    """Fix ended months and give what is due (achievements, worlds) before showing the garden."""
    garden.lock_finished_months(db, user.id, local_today())
    achievements.check(db, user)


def decor_read(d: Decor) -> dict:
    return {"id": d.id, "code": d.code, "title": d.title, "image": d.image, "kind": d.kind}


def user_decor_read(ud: UserDecor) -> dict:
    return {
        "id": ud.id, "decor": decor_read(ud.decor), "obtained_at": ud.obtained_at,
        "source": ud.source, "world_id": ud.world_id,
        "territory_id": getattr(ud, "territory_id", None), "pos_x": ud.pos_x, "pos_y": ud.pos_y,
        "is_placed": ud.is_placed,
        "memories": [{"id": m.entry.id, "title": m.entry.title, "date": m.entry.date}
                     for m in ud.memories],
    }  # fmt: skip


def _opened(db: Session, user: User) -> dict[int, object]:
    rows = db.execute(select(UserWorld.world_id, UserWorld.unlocked_at)
                      .where(UserWorld.user_id == user.id))  # fmt: skip
    return dict(rows.all())


def _world_read(world: GardenWorld, opened: dict, metrics, placed: int) -> dict:
    return {
        "id": world.id, "title": world.title, "description": world.description,
        "theme": world.theme, "background": world.background,
        "season": None, "flowers": [f.code for f in world.flowers],
        "unlocked": world.id in opened, "unlocked_at": opened.get(world.id),
        "unlock_hint": achievements.rule_text(world.unlock_rule),
        "progress": achievements.progress(world.unlock_rule, metrics), "placed": placed,
    }  # fmt: skip


def list_worlds(db: Session, user: User) -> list[dict]:
    refresh(db, user)
    opened = _opened(db, user)
    metrics = achievements.Metrics(db, user)
    placed = dict(db.execute(
        select(UserDecor.world_id, func.count()).where(UserDecor.user_id == user.id,
                                                       UserDecor.is_placed)
        .group_by(UserDecor.world_id)
    ).all())  # fmt: skip
    worlds = db.scalars(select(GardenWorld).order_by(GardenWorld.order, GardenWorld.id))
    return [_world_read(w, opened, metrics, placed.get(w.id, 0)) for w in worlds]


def world_detail(db: Session, user: User, world_id: int) -> dict:
    world = db.get(GardenWorld, world_id)
    if world is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Не найдено.")
    refresh(db, user)
    opened = _opened(db, user)
    if world.id not in opened:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Этот мир ещё закрыт.")
    decors = db.scalars(
        select(UserDecor).where(UserDecor.user_id == user.id, UserDecor.world_id == world.id,
                                UserDecor.is_placed)
        .options(selectinload(UserDecor.memories).selectinload(MemoryLink.entry))
        .order_by(UserDecor.id)
    ).all()  # fmt: skip
    data = _world_read(world, opened, achievements.Metrics(db, user), len(decors))
    data["decors"] = [user_decor_read(d) for d in decors]
    return data


def inventory(db: Session, user: User) -> list[dict]:
    refresh(db, user)
    items = db.scalars(
        select(UserDecor).where(UserDecor.user_id == user.id)
        .options(selectinload(UserDecor.memories).selectinload(MemoryLink.entry))
        .order_by(UserDecor.obtained_at, UserDecor.id)
    ).all()  # fmt: skip
    return [user_decor_read(d) for d in items]


def place(db: Session, user: User, item: UserDecor, data: DecorPlace) -> UserDecor:
    """Put the decoration into an open world (or an open valley territory, stage 10)."""
    if (data.world_id is None) == (data.territory_id is None):
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            detail="Укажите либо мир сада, либо территорию долины.")  # fmt: skip
    if data.world_id is not None:
        if db.get(GardenWorld, data.world_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Мир не найден.")
        if data.world_id not in _opened(db, user):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Этот мир ещё закрыт.")
        item.world_id = data.world_id
        if hasattr(item, "territory_id"):
            item.territory_id = None
    else:
        if not TERRITORY_CHECK:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Территории недоступны.")
        for check in TERRITORY_CHECK:
            check(db, user, data.territory_id)
        item.world_id = None
        item.territory_id = data.territory_id
    item.pos_x, item.pos_y, item.is_placed = data.pos_x, data.pos_y, True
    db.commit()
    db.refresh(item)
    return item


def remove(db: Session, item: UserDecor) -> UserDecor:
    item.is_placed = False
    item.world_id = None
    if hasattr(item, "territory_id"):
        item.territory_id = None
    db.commit()
    db.refresh(item)
    return item


def link_memory(db: Session, user: User, item: UserDecor, entry_id: int) -> UserDecor:
    if item.decor.kind is not DecorKind.memory:
        message = "Воспоминания хранят только декорации Memory Corner."
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=message)
    check_related(db, JournalEntry, entry_id, user, "Нельзя использовать чужую запись.")
    if not any(m.entry_id == entry_id for m in item.memories):
        item.memories.append(MemoryLink(entry_id=entry_id))
        db.commit()
    db.refresh(item)
    return item


def unlink_memory(db: Session, item: UserDecor, entry_id: int) -> UserDecor:
    item.memories = [m for m in item.memories if m.entry_id != entry_id]
    db.commit()
    db.refresh(item)
    return item


def garden_progress(db: Session, user: User) -> dict:
    """All counters by SQL aggregation: func.count with GROUP BY (spec §3.14)."""
    refresh(db, user)
    by_stage = dict(db.execute(
        select(MonthPlan.final_stage, func.count())
        .where(MonthPlan.user_id == user.id, MonthPlan.final_stage.is_not(None))
        .group_by(MonthPlan.final_stage)
    ).all())  # fmt: skip
    worlds_open, worlds_total = db.execute(
        select(func.count(case((UserWorld.id.is_not(None), 1))), func.count(GardenWorld.id))
        .select_from(GardenWorld)
        .outerjoin(UserWorld, (UserWorld.world_id == GardenWorld.id)
                   & (UserWorld.user_id == user.id))
    ).one()  # fmt: skip
    ach_earned, ach_total = db.execute(
        select(func.count(UserAchievement.id), func.count(Achievement.id))
        .select_from(Achievement)
        .outerjoin(UserAchievement, (UserAchievement.achievement_id == Achievement.id)
                   & (UserAchievement.user_id == user.id))
    ).one()  # fmt: skip
    decor_owned = db.scalar(select(func.count(func.distinct(UserDecor.decor_id)))
                            .where(UserDecor.user_id == user.id))  # fmt: skip
    data = {
        "bouquets": sum(by_stage.values()), "bouquets_by_stage": by_stage,
        "worlds_open": worlds_open, "worlds_total": worlds_total,
        "decor_owned": decor_owned or 0, "decor_total": db.scalar(select(func.count(Decor.id))),
        "journal_entries": db.scalar(select(func.count(JournalEntry.id))
                                     .where(JournalEntry.user_id == user.id)),
        "achievements_earned": ach_earned, "achievements_total": ach_total,
        "milestones_done": db.scalar(select(func.count(Milestone.id)).join(Goal).where(
            Goal.user_id == user.id, Milestone.status == MilestoneStatus.done)),
    }  # fmt: skip
    for extra in PROGRESS_EXTRAS:
        data.update(extra(db, user))
    return data


def current_season(db: Session, user: User) -> dict:
    month = local_today().month
    season = next((s for s in db.scalars(select(Season)) if s.contains(month)), None)
    if season is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Сезоны не загружены.")
    flower = db.scalar(select(Flower).where(Flower.season_id == season.id).order_by(Flower.order))
    owned = set(db.scalars(select(UserDecor.decor_id).where(UserDecor.user_id == user.id)))
    collections = db.scalars(select(SeasonCollection).where(SeasonCollection.season_id == season.id)
                             .order_by(SeasonCollection.id))  # fmt: skip
    return {
        "name": season.name, "label": SEASON_LABELS[season.name],
        "flower": flower.code if flower else None,
        "collections": [
            {"id": c.id, "title": c.title,
             "decors": [{**decor_read(d), "owned": d.id in owned} for d in c.decors]}
            for c in collections
        ],
    }  # fmt: skip


def achievement_list(db: Session, user: User) -> list[dict]:
    refresh(db, user)
    earned = dict(db.execute(select(UserAchievement.achievement_id, UserAchievement.earned_at)
                             .where(UserAchievement.user_id == user.id)).all())  # fmt: skip
    seasons = {s.id: s.name for s in db.scalars(select(Season))}
    metrics = achievements.Metrics(db, user)
    result = []
    for a in db.scalars(select(Achievement).order_by(Achievement.id)):
        result.append({
            "id": a.id, "code": a.code, "title": a.title, "description": a.description,
            "icon": a.icon, "category": a.category,
            "condition": achievements.rule_text(a.rule), "season": seasons.get(a.season_id),
            "reward": decor_read(a.reward_decor) if a.reward_decor else None,
            "earned_at": earned.get(a.id),
            "progress": None if a.id in earned else achievements.progress(a.rule, metrics),
        })  # fmt: skip
    return result
