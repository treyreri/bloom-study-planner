"""Schemas for garden worlds, decor, Memory Corner, Garden Progress, seasons, achievements."""

import datetime as dt

from pydantic import BaseModel, Field

from app.models.achievements import AchievementCategory
from app.models.worlds import DecorKind
from app.schemas.i18n import RefStr


class DecorRead(BaseModel):
    id: int
    code: str
    title: RefStr
    image: str
    kind: DecorKind


class RuleProgress(BaseModel):
    current: int
    needed: int


class MemoryBrief(BaseModel):
    id: int
    title: str
    date: dt.date


class UserDecorRead(BaseModel):
    id: int = Field(description="id предмета в инвентаре")
    decor: DecorRead
    obtained_at: dt.datetime
    source: str
    world_id: int | None
    territory_id: int | None = None
    pos_x: int
    pos_y: int
    is_placed: bool
    memories: list[MemoryBrief] = Field(default_factory=list)


class WorldRead(BaseModel):
    id: int
    title: RefStr
    description: RefStr
    theme: str
    background: str
    season: str | None
    flowers: list[str]
    unlocked: bool
    unlocked_at: dt.datetime | None
    unlock_hint: RefStr = Field(description="Условие открытия словами")
    progress: RuleProgress | None
    placed: int = 0


class WorldDetail(WorldRead):
    decors: list[UserDecorRead]


class DecorPlace(BaseModel):
    world_id: int | None = Field(default=None, description="Открытый мир сада")
    territory_id: int | None = Field(default=None, description="Открытая территория долины")
    pos_x: int = Field(default=50, ge=0, le=100, description="Позиция в процентах ширины")
    pos_y: int = Field(default=50, ge=0, le=100, description="Позиция в процентах высоты")


class MemoryLinkIn(BaseModel):
    entry_id: int


class StageCount(BaseModel):
    sprout: int = 0
    stem: int = 0
    bud: int = 0
    bloom: int = 0


class GardenProgress(BaseModel):
    bouquets: int
    bouquets_by_stage: StageCount
    worlds_open: int
    worlds_total: int
    decor_owned: int
    decor_total: int
    journal_entries: int
    achievements_earned: int
    achievements_total: int
    milestones_done: int
    territories_open: int = 0
    territories_total: int = 0
    secrets_found: int = 0
    secrets_total: int = 0


class CollectionDecor(DecorRead):
    owned: bool


class CollectionRead(BaseModel):
    id: int
    title: RefStr
    decors: list[CollectionDecor]


class SeasonCurrent(BaseModel):
    name: str
    label: RefStr
    flower: str | None
    collections: list[CollectionRead]


class AchievementRead(BaseModel):
    id: int
    code: str
    title: RefStr
    description: RefStr
    icon: str
    category: AchievementCategory
    condition: str
    season: str | None
    reward: DecorRead | None
    earned_at: dt.datetime | None
    progress: RuleProgress | None
