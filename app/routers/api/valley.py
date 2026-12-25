"""Activity streak and Starlight Valley (spec §5.9). Opening is decided by the server only."""

from fastapi import APIRouter

from app.core.deps import CurrentUser, DbSession
from app.schemas.valley import (
    ExploreIn,
    ExploreResult,
    GameWorldMap,
    GameWorldRead,
    InteractResult,
    StreakInfo,
    TerritoryDetail,
)
from app.services import valley

router = APIRouter(tags=["valley"])


@router.get("/activity/streak", response_model=StreakInfo,
            summary="Streak активности, дни месяца и следующая территория")  # fmt: skip
def streak(user: CurrentUser, db: DbSession):
    return valley.streak_info(db, user)


@router.get("/game-worlds/", response_model=list[GameWorldRead], summary="Игровые миры")
def list_game_worlds(user: CurrentUser, db: DbSession):
    return valley.list_game_worlds(db, user)


@router.get("/game-worlds/{world_id}", response_model=GameWorldMap,
            summary="Карта мира: открытые территории и тени закрытых с порогом")  # fmt: skip
def world_map(world_id: int, user: CurrentUser, db: DbSession):
    return valley.world_map(db, user, world_id)


@router.get("/territories/{territory_id}", response_model=TerritoryDetail,
            summary="Открытая территория (закрытая — 403)")  # fmt: skip
def territory(territory_id: int, user: CurrentUser, db: DbSession):
    return valley.territory_detail(db, user, territory_id)


@router.post("/territories/{territory_id}/explore", response_model=ExploreResult,
             summary="Исследовать точку: сервер проверяет скрытый объект рядом")  # fmt: skip
def explore(territory_id: int, data: ExploreIn, user: CurrentUser, db: DbSession):
    return valley.explore(db, user, territory_id, data.pos_x, data.pos_y)


@router.post("/territories/{territory_id}/objects/{object_id}/interact",
             response_model=InteractResult, summary="Взаимодействие с объектом")  # fmt: skip
def interact(territory_id: int, object_id: int, user: CurrentUser, db: DbSession):
    return valley.interact(db, user, territory_id, object_id)
