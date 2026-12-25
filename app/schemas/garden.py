"""Schemas for flowers and the month garden."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.i18n import RefStr

Stage = Literal["sprout", "stem", "bud", "bloom"]


class FlowerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    title: RefStr
    season: str | None = Field(validation_alias="season_name")
    sprite_sprout: str
    sprite_stem: str
    sprite_bud: str
    sprite_bloom: str
    order: int


class MonthGarden(BaseModel):
    """Progress of the month and the sprite of its flower at the current stage."""

    total: int
    done: int
    percent: int
    stage: Stage
    flower: str | None
    sprite: str | None
    is_final: bool


class Bouquet(BaseModel):
    """A fixed bouquet: an ended month with its final stage and the flower that grew."""

    month_id: int
    year: int
    month: int
    title: str
    stage: Stage
    flower: str | None
    sprite: str | None
    percent: int
