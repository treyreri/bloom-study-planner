"""bag: things to bring — a list per subject and the marks of a date (spec §3.14, §4)."""

import datetime as dt

from sqlalchemy import Boolean, Date, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class SubjectItem(Base):
    """A thing a subject needs: «Ноутбук», «Калькулятор»…"""

    __tablename__ = "subject_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(100))

    def __str__(self) -> str:
        return self.title


class BagItem(Base):
    """
    State of one thing on one date: «Уже в сумке» (packed) for a computed item, or a one-off
    extra item (is_extra). Computed items without a row are simply not packed yet.
    """

    __tablename__ = "bag_items"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "date", "normalized_title", name="uq_bag_items_user_date_title"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    date: Mapped[dt.date] = mapped_column(Date)
    normalized_title: Mapped[str] = mapped_column(String(100))
    display_title: Mapped[str] = mapped_column(String(100))
    is_extra: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    packed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
