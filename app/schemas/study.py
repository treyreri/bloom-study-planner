"""Schemas for subjects, deadlines and the weekly schedule."""

import re
from datetime import date, time

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.study import DeadlineKind

HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _check_color(value: str | None) -> str | None:
    if value is not None and not HEX_COLOR.match(value):
        raise ValueError("Цвет в формате #RRGGBB.")
    return value


class SubjectBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    color: str


class SubjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100, examples=["SQL"])
    color: str = Field(default="#FF0080", examples=["#FF0080"])
    teacher: str = Field(default="", max_length=150, examples=["Иванова А. П."])
    room: str = Field(default="", max_length=50, examples=["214"])

    _color = field_validator("color")(_check_color)


class SubjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    color: str | None = None
    teacher: str | None = Field(default=None, max_length=150)
    room: str | None = Field(default=None, max_length=50)

    _color = field_validator("color")(_check_color)


class SubjectRead(SubjectBrief):
    teacher: str
    room: str


class DeadlineCreate(BaseModel):
    subject_id: int
    title: str = Field(min_length=1, max_length=200, examples=["Экзамен по SQL"])
    kind: DeadlineKind = Field(examples=["exam"])
    due_date: date


class DeadlineUpdate(BaseModel):
    subject_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    kind: DeadlineKind | None = None
    due_date: date | None = None


class DeadlineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: int
    subject: SubjectBrief
    title: str
    kind: DeadlineKind
    due_date: date


class DeadlineUpcoming(DeadlineRead):
    days_left: int


class ScheduleSlotCreate(BaseModel):
    subject_id: int
    weekday: int = Field(ge=0, le=5, description="0 = понедельник … 5 = суббота")
    start_time: time = Field(examples=["09:00"])
    end_time: time = Field(examples=["10:30"])

    @model_validator(mode="after")
    def start_before_end(self) -> "ScheduleSlotCreate":
        if self.start_time >= self.end_time:
            raise ValueError("Начало пары должно быть раньше конца.")
        return self


class ScheduleSlotUpdate(BaseModel):
    subject_id: int | None = None
    weekday: int | None = Field(default=None, ge=0, le=5)
    start_time: time | None = None
    end_time: time | None = None


class ScheduleSlotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: int
    subject: SubjectBrief
    weekday: int
    start_time: time
    end_time: time
