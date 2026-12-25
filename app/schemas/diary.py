"""Schemas for weekly reflections."""

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _monday(value: dt.date | None) -> dt.date | None:
    if value is not None and value.weekday() != 0:
        raise ValueError("Неделя начинается с понедельника.")
    return value


class ReflectionCreate(BaseModel):
    week_start: dt.date = Field(examples=["2026-12-21"], description="Понедельник недели")
    mood: int = Field(ge=1, le=5, examples=[4])
    proud_of: str = Field(default="", max_length=5000, examples=["Сдала лабораторную по SQL"])
    failed: str = Field(default="", max_length=5000)
    carry_over: str = Field(default="", max_length=5000)
    next_week_plan: str = Field(default="", max_length=5000)

    _week = field_validator("week_start")(_monday)


class ReflectionUpdate(BaseModel):
    week_start: dt.date | None = None
    mood: int | None = Field(default=None, ge=1, le=5)
    proud_of: str | None = Field(default=None, max_length=5000)
    failed: str | None = Field(default=None, max_length=5000)
    carry_over: str | None = Field(default=None, max_length=5000)
    next_week_plan: str | None = Field(default=None, max_length=5000)

    _week = field_validator("week_start")(_monday)


class ReflectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    week_start: dt.date
    mood: int
    proud_of: str
    failed: str
    carry_over: str
    next_week_plan: str
