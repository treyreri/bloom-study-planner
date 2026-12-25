"""Schemas for university applications and their document checklists (spec §3.10, §5.9)."""

import datetime as dt
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator


def check_timezone(value: str | None) -> str | None:
    """An IANA time zone name (Asia/Dushanbe, America/New_York…)."""
    if value is None:
        return value
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("Неизвестный часовой пояс.") from exc
    return value


class ApplicationCreate(BaseModel):
    university: str = Field(min_length=1, max_length=200, examples=["Университет А"])
    program: str = Field(default="", max_length=200, examples=["Computer Science"])
    round: str = Field(default="", max_length=100, examples=["Early Action"])
    deadline_date: dt.date = Field(examples=["2027-01-15"])
    deadline_time: dt.time | None = Field(
        default=None, description="Только если вуз указал точное время", examples=["23:59"]
    )
    timezone: str | None = Field(
        default=None, description="Часовой пояс вуза (IANA); по умолчанию — часовой пояс сайта",
        examples=["America/New_York"],
    )  # fmt: skip
    portal_url: str = Field(default="", max_length=500)
    notes: str = Field(default="", max_length=5000)

    _tz = field_validator("timezone")(check_timezone)


class ApplicationUpdate(BaseModel):
    university: str | None = Field(default=None, min_length=1, max_length=200)
    program: str | None = Field(default=None, max_length=200)
    round: str | None = Field(default=None, max_length=100)
    deadline_date: dt.date | None = None
    deadline_time: dt.time | None = None
    timezone: str | None = None
    portal_url: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=5000)
    submitted: bool | None = Field(
        default=None, description="Кнопка «Заявка подана» (true) или отмена отметки (false)"
    )

    _tz = field_validator("timezone")(check_timezone)


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    university: str
    program: str
    round: str
    deadline_date: dt.date
    deadline_time: dt.time | None
    timezone: str
    deadline_at: dt.datetime | None = Field(
        description="Точный срок в UTC (только если указано время)"
    )
    portal_url: str
    notes: str
    submitted_at: dt.datetime | None
    is_overdue: bool
    ready_count: int
    total: int


class DocumentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200, examples=["Выписка оценок"])


class DocumentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    ready: bool | None = None
    position: int | None = Field(default=None, ge=0, description="Новое место в списке, с 0")


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int
    title: str
    position: int
    ready: bool


class DocumentCopy(BaseModel):
    from_application_id: int = Field(description="Заявка, из которой копируются названия")
