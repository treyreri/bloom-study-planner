"""Schemas for Brain Dump and its conversion into other objects."""

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.braindump import ConvertType
from app.models.planner import Priority
from app.models.wishlist import WishCategory


class BrainDumpCreate(BaseModel):
    text: str = Field(min_length=1, max_length=2000, examples=["Купить тетрадь для конспектов"])


class BrainDumpUpdate(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=2000)


class BrainDumpRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    text: str
    created_at: dt.datetime
    is_processed: bool
    converted_type: ConvertType | None
    converted_id: int | None


class BrainDumpConvert(BaseModel):
    type: ConvertType
    title: str | None = Field(
        default=None, max_length=200, description="По умолчанию — текст записи"
    )
    date: dt.date | None = Field(default=None, description="Для task: дата задачи (обязательна)")
    priority: Priority = Priority.mid
    category: WishCategory = Field(
        default=WishCategory.idea, description="Для idea: категория в Wishlist"
    )

    @model_validator(mode="after")
    def task_needs_date(self) -> "BrainDumpConvert":
        if self.type is ConvertType.task and self.date is None:
            raise ValueError("Для задачи нужна дата.")
        return self


class BrainDumpConverted(BaseModel):
    item: BrainDumpRead
    type: ConvertType
    id: int
    url: str
