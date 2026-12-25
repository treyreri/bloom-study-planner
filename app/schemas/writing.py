"""Schemas for Writing prompts and entries (§3.13) and Future Me letters (§3.18, §5.9)."""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.admissions import check_timezone

Genre = Literal["choice", "alt_life", "letter", "mystery", "debate"]


# --- prompts ----------------------------------------------------------------------------


class PromptCreate(BaseModel):
    locale: str = Field(min_length=1, max_length=20, examples=["ar"])
    genre: Genre
    question: str = Field(min_length=1, max_length=1000)


class PromptUpdate(BaseModel):
    genre: Genre | None = None
    question: str | None = Field(default=None, min_length=1, max_length=1000)


class PromptRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    locale: str
    genre: str
    question: str
    own: bool = Field(description="Свой вопрос (можно менять); иначе общая подборка")


class PromptDraw(BaseModel):
    language_id: int
    genre: Genre | None = Field(default=None, description="Без жанра — из всех жанров")


# --- writing ----------------------------------------------------------------------------


class WritingCreate(BaseModel):
    language_id: int
    title: str = Field(default="", max_length=200, examples=["Мои мечты"])
    prompt_snapshot: str | None = Field(default=None, max_length=1000,
                                        description="Копия вопроса на момент записи")  # fmt: skip
    body: str = Field(default="", max_length=100_000)
    status: Literal["draft", "done"] = "draft"


class WritingUpdate(BaseModel):
    revision: int = Field(description="Версия, которую видел клиент; устаревшая даёт 409")
    title: str | None = Field(default=None, max_length=200)
    prompt_snapshot: str | None = Field(default=None, max_length=1000)
    body: str | None = Field(default=None, max_length=100_000)
    status: Literal["draft", "done"] | None = None


class WritingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    language_id: int
    title: str
    prompt_snapshot: str | None
    body: str
    status: str
    revision: int
    created_at: dt.datetime
    updated_at: dt.datetime


# --- letters ----------------------------------------------------------------------------


class LetterCreate(BaseModel):
    envelope_title: str = Field(min_length=1, max_length=200, examples=["Первое лето после школы"])
    body: str = Field(default="", max_length=50_000)
    open_date: dt.date = Field(examples=["2027-06-17"])
    timezone: str | None = Field(default=None, description="IANA; по умолчанию — зона сайта",
                                 examples=["Asia/Dushanbe"])  # fmt: skip

    _tz = field_validator("timezone")(check_timezone)


class LetterUpdate(BaseModel):
    envelope_title: str | None = Field(default=None, min_length=1, max_length=200)
    body: str | None = Field(default=None, max_length=50_000)
    open_date: dt.date | None = None
    timezone: str | None = None

    _tz = field_validator("timezone")(check_timezone)


class LetterMeta(BaseModel):
    """Only the envelope: never the text."""

    id: int
    envelope_title: str
    open_date: dt.date
    timezone: str
    unlock_at: dt.datetime | None
    sealed_at: dt.datetime | None
    opened_at: dt.datetime | None
    created_at: dt.datetime
    status: Literal["draft", "sealed", "ready", "opened"] = Field(
        description="draft — черновик; sealed — ждёт даты; ready — можно открыть; opened — открыто"
    )


class LetterRead(LetterMeta):
    body: str | None = Field(description="Текст только у черновика и уже открытого письма")
