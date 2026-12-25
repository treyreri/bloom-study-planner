"""Schemas for habits and their daily checks."""

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field


class HabitCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150, examples=["Выпить 8 стаканов воды"])
    emoji: str = Field(default="🌷", min_length=1, max_length=20, examples=["💧"])
    is_active: bool = True


class HabitUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=150)
    emoji: str | None = Field(default=None, min_length=1, max_length=20)
    is_active: bool | None = Field(default=None, description="false — привычка на паузе")


class HabitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    emoji: str
    is_active: bool
    streak: int = 0
    checked_today: bool = False
    checks: list[dt.date] = Field(default_factory=list, description="Отметки за выбранный месяц")


class HabitCheckIn(BaseModel):
    date: dt.date | None = Field(default=None, description="По умолчанию — сегодня")


class HabitCheckResult(BaseModel):
    habit_id: int
    date: dt.date
    checked: bool
    streak: int


class HabitStreak(BaseModel):
    habit_id: int
    streak: int
