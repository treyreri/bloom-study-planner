"""Schemas for the activity streak and Starlight Valley (spec §3.24, §5.9)."""

import datetime as dt

from pydantic import BaseModel, Field

from app.models.valley import ObjectKind
from app.schemas.i18n import RefStr
from app.schemas.worlds import DecorRead, UserDecorRead


class NextTerritory(BaseModel):
    id: int
    code: str
    title: RefStr
    threshold: int = Field(description="Нужная длина streak, дней")
    days_left: int


class StreakInfo(BaseModel):
    current: int = Field(description="Дней активности подряд (сегодня или вчера — последний)")
    best: int
    days_this_month: list[dt.date]
    valley_open: bool
    territories_open: int
    territories_total: int
    next: NextTerritory | None


class GameWorldRead(BaseModel):
    id: int
    code: str
    title: RefStr
    description: RefStr
    background: str
    unlocked: bool
    territories_open: int
    territories_total: int


class TerritoryBrief(BaseModel):
    id: int
    code: str
    title: RefStr
    description: RefStr = Field(description="Пусто, пока территория закрыта")
    background: str = Field(description="Пусто, пока территория закрыта (видна только тень)")
    map_x: int
    map_y: int
    unlocked: bool
    threshold: int | None
    days_left: int | None
    hint: RefStr | None
    aria_label: RefStr


class GameWorldMap(BaseModel):
    id: int
    code: str
    title: RefStr
    description: RefStr
    streak: int
    unlocked: bool
    territories: list[TerritoryBrief]


class WorldObjectRead(BaseModel):
    id: int
    code: str
    kind: ObjectKind
    title: RefStr
    description: RefStr
    image: str
    pos_x: int
    pos_y: int
    found: bool = Field(description="Объект уже найден или с ним уже взаимодействовали")
    state: dict
    reward: DecorRead | None


class TerritoryDetail(BaseModel):
    id: int
    code: str
    title: RefStr
    description: RefStr
    background: str
    world_id: int
    objects: list[WorldObjectRead] = Field(description="Скрытые объекты — только найденные")
    decors: list[UserDecorRead]
    secrets_found: int
    secrets_total: int


class ExploreIn(BaseModel):
    pos_x: int = Field(ge=0, le=100, examples=[42])
    pos_y: int = Field(ge=0, le=100, examples=[63])


class Reward(BaseModel):
    type: str
    code: str
    title: RefStr
    decor: RefStr | None = None


class ExploreResult(BaseModel):
    found: bool
    object: WorldObjectRead | None
    rewards: list[Reward]
    message: RefStr


class InteractResult(BaseModel):
    object: WorldObjectRead
    state: dict
    message: RefStr
    rewards: list[Reward]
