"""Garden worlds, decor and Memory Corner, Garden Progress, seasons, achievements (spec §5.7)."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.core.deps import CurrentUser, DbSession, get_owned_or_404
from app.models.worlds import UserDecor
from app.schemas.worlds import (
    AchievementRead,
    DecorPlace,
    GardenProgress,
    MemoryLinkIn,
    SeasonCurrent,
    UserDecorRead,
    WorldDetail,
    WorldRead,
)
from app.services import worlds

router = APIRouter(tags=["garden"])


@router.get("/worlds/", response_model=list[WorldRead],
            summary="Миры: открытые и закрытые с условием открытия")  # fmt: skip
def list_worlds(user: CurrentUser, db: DbSession):
    return worlds.list_worlds(db, user)


@router.get("/worlds/{world_id}", response_model=WorldDetail,
            summary="Мир с размещёнными декорациями (закрытый — 403)")  # fmt: skip
def read_world(world_id: int, user: CurrentUser, db: DbSession):
    return worlds.world_detail(db, user, world_id)


@router.get("/decor/inventory", response_model=list[UserDecorRead], summary="Инвентарь декораций")
def inventory(user: CurrentUser, db: DbSession):
    return worlds.inventory(db, user)


@router.patch("/decor/{item_id}/place", response_model=UserDecorRead,
              summary="Разместить или переместить декорацию")  # fmt: skip
def place(item_id: int, data: DecorPlace, user: CurrentUser, db: DbSession):
    item = get_owned_or_404(db, UserDecor, item_id, user)
    return worlds.user_decor_read(worlds.place(db, user, item, data))


@router.post("/decor/{item_id}/remove", response_model=UserDecorRead,
             summary="Убрать в инвентарь")  # fmt: skip
def remove(item_id: int, user: CurrentUser, db: DbSession):
    item = get_owned_or_404(db, UserDecor, item_id, user)
    return worlds.user_decor_read(worlds.remove(db, item))


@router.post("/decor/{item_id}/memories", response_model=UserDecorRead,
             summary="Привязать воспоминание (Memory Corner)")  # fmt: skip
def link_memory(item_id: int, data: MemoryLinkIn, user: CurrentUser, db: DbSession):
    item = get_owned_or_404(db, UserDecor, item_id, user)
    return worlds.user_decor_read(worlds.link_memory(db, user, item, data.entry_id))


@router.delete("/decor/{item_id}/memories", response_model=UserDecorRead,
               summary="Отвязать воспоминание")  # fmt: skip
def unlink_memory(
    item_id: int, user: CurrentUser, db: DbSession, entry_id: Annotated[int, Query()]
):
    item = get_owned_or_404(db, UserDecor, item_id, user)
    return worlds.user_decor_read(worlds.unlink_memory(db, item, entry_id))


@router.get("/garden/progress", response_model=GardenProgress, summary="Garden Progress")
def garden_progress(user: CurrentUser, db: DbSession):
    return worlds.garden_progress(db, user)


@router.get("/seasons/current", response_model=SeasonCurrent,
            summary="Текущий сезон и его коллекции")  # fmt: skip
def current_season(user: CurrentUser, db: DbSession):
    return worlds.current_season(db, user)


@router.get("/achievements/", response_model=list[AchievementRead],
            summary="Все достижения с отметкой полученных")  # fmt: skip
def list_achievements(user: CurrentUser, db: DbSession):
    return worlds.achievement_list(db, user)
