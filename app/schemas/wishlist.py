"""Schemas for Wishlist."""

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field

from app.models.wishlist import WishCategory, WishStatus


class WishCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200, examples=["Съездить в Самарканд"])
    category: WishCategory = WishCategory.wish
    description: str = Field(default="", max_length=5000)
    date: dt.date | None = Field(default=None, description="По умолчанию — сегодня")


class WishUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    category: WishCategory | None = None
    description: str | None = Field(default=None, max_length=5000)
    status: WishStatus | None = None
    date: dt.date | None = None


class WishDone(BaseModel):
    done_at: dt.date | None = Field(default=None, description="По умолчанию — сегодня")


class WishRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    category: WishCategory
    description: str
    image_url: str | None
    status: WishStatus
    date: dt.date
    done_at: dt.date | None


class WishFilters(BaseModel):
    category: WishCategory | None = None
    status: WishStatus | None = None
