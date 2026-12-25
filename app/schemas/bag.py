"""Schemas for subject items and the bag of a date (spec §3.14, §5.9)."""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SubjectItemCreate(BaseModel):
    title: str = Field(min_length=1, max_length=100, examples=["Ноутбук"])


class SubjectItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: int
    title: str


class BagSubject(BaseModel):
    id: int
    name: str
    color: str


class BagEntry(BaseModel):
    title: str
    key: str = Field(description="Название без лишних пробелов и в нижнем регистре")
    subjects: list[BagSubject] = Field(description="Предметы дня, которым нужна эта вещь")
    packed: bool
    is_extra: bool


class Bag(BaseModel):
    date: dt.date
    has_classes: bool
    items: list[BagEntry]


class BagChange(BaseModel):
    """One change: a mark «Уже в сумке», or adding / removing a one-off item of the date."""

    title: str = Field(min_length=1, max_length=100, examples=["Распечатанное эссе"])
    packed: bool | None = None
    extra: Literal["add", "remove"] | None = None
