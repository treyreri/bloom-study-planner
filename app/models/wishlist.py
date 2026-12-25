"""wishlist: wishes, ideas, experiences… with a "done" date (§3.21)."""

import datetime as dt
from enum import StrEnum

from sqlalchemy import Date, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class WishCategory(StrEnum):
    wish = "wish"
    idea = "idea"
    experience = "experience"
    skill = "skill"
    book = "book"
    place = "place"
    thing = "thing"


class WishStatus(StrEnum):
    active = "active"
    done = "done"


class WishItem(Base):
    __tablename__ = "wish_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    category: Mapped[WishCategory] = mapped_column(
        Enum(WishCategory, name="wish_category", native_enum=False, create_constraint=True,
             length=12),
        default=WishCategory.wish, server_default=WishCategory.wish.value,
    )  # fmt: skip
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    image_path: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[WishStatus] = mapped_column(
        Enum(WishStatus, name="wish_status", native_enum=False, create_constraint=True, length=10),
        default=WishStatus.active, server_default=WishStatus.active.value,
    )  # fmt: skip
    date: Mapped[dt.date] = mapped_column(Date)
    done_at: Mapped[dt.date | None] = mapped_column(Date)

    @property
    def image_url(self) -> str | None:
        return f"/media/{self.image_path}" if self.image_path else None
