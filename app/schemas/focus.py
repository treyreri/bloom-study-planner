"""Schemas for the study timer (pomodoro) and its statistics."""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.focus import FocusStatus
from app.schemas.study import SubjectBrief

Period = Literal["week", "month"]


class PomodoroCreate(BaseModel):
    subject_id: int | None = None
    started_at: dt.datetime | None = Field(
        default=None, description="Начало сессии (UTC); по умолчанию — сейчас минус длительность"
    )
    duration_min: int = Field(ge=1, le=180, examples=[25])


class PomodoroRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: int | None
    subject: SubjectBrief | None
    started_at: dt.datetime
    duration_min: int


class SubjectMinutes(BaseModel):
    subject_id: int | None
    name: str
    color: str
    minutes: int


class DayMinutes(BaseModel):
    date: dt.date
    minutes: int


class PomodoroStats(BaseModel):
    period: Period
    start: dt.date
    end: dt.date
    total_minutes: int
    sessions: int
    by_subject: list[SubjectMinutes]
    by_day: list[DayMinutes]


class FocusSessionCreate(BaseModel):
    task_id: int
    planned_min: int = Field(default=50, ge=1, le=240, description="Продолжительность сессии")


class FocusSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int | None
    task_title: str | None = None
    planned_min: int
    actual_min: int
    started_at: dt.datetime
    ended_at: dt.datetime | None
    paused_at: dt.datetime | None
    paused_total_sec: int
    status: FocusStatus


class FocusTaskMinutes(BaseModel):
    task_id: int | None
    title: str
    minutes: int


class FocusStats(BaseModel):
    period: Period
    start: dt.date
    end: dt.date
    total_minutes: int
    sessions: int
    by_task: list[FocusTaskMinutes]
