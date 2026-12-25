"""Schemas for Memory Garden (journal), photos, tags, «В этот день» and the archive."""

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field, field_validator

TAG_MAX = 50


def _clean_tags(value: list[str] | None) -> list[str] | None:
    if value is None:
        return None
    seen: dict[str, str] = {}
    for raw in value:
        name = raw.strip().lstrip("#").strip()
        if not name:
            continue
        if len(name) > TAG_MAX:
            raise ValueError(f"Тег не длиннее {TAG_MAX} символов.")
        seen.setdefault(name.lower(), name)
    if len(seen) > 20:
        raise ValueError("Не больше 20 тегов у записи.")
    return list(seen.values())


class JournalCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200, examples=["Первый снег"])
    text: str = Field(default="", max_length=20000, examples=["Шли из библиотеки, и пошёл снег."])
    date: dt.date | None = Field(default=None, description="По умолчанию — сегодня")
    mood: int | None = Field(default=None, ge=1, le=5)
    tags: list[str] = Field(default_factory=list, examples=[["зима", "друзья"]])

    _tags = field_validator("tags")(_clean_tags)


class JournalUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    text: str | None = Field(default=None, max_length=20000)
    date: dt.date | None = None
    mood: int | None = Field(default=None, ge=1, le=5)
    tags: list[str] | None = None

    _tags = field_validator("tags")(_clean_tags)


class PhotoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    url: str
    uploaded_at: dt.datetime


class JournalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    text: str
    date: dt.date
    mood: int | None
    tags: list[str] = Field(validation_alias="tag_names")
    photos: list[PhotoRead]
    created_at: dt.datetime
    updated_at: dt.datetime


class JournalFilters(BaseModel):
    search: str | None = Field(default=None, description="Заголовок, текст или тег")
    tag: str | None = None
    year: int | None = Field(default=None, ge=2000, le=2100)
    month: int | None = Field(default=None, ge=1, le=12)
    mood: int | None = Field(default=None, ge=1, le=5)


class ArchiveMonth(BaseModel):
    year: int
    month: int
    count: int


class TagCreate(BaseModel):
    name: str = Field(min_length=1, max_length=TAG_MAX, examples=["друзья"])


class TagUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=TAG_MAX)


class TagRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
