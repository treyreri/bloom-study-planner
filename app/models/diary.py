"""diary: WeeklyReflection (spec §4)."""

from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class WeeklyReflection(Base):
    __tablename__ = "weekly_reflections"
    __table_args__ = (
        UniqueConstraint("user_id", "week_start", name="uq_weekly_reflections_user_week"),
        CheckConstraint("mood BETWEEN 1 AND 5", name="mood_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    week_start: Mapped[date] = mapped_column(Date)  # Monday
    mood: Mapped[int] = mapped_column(Integer)
    proud_of: Mapped[str] = mapped_column(Text, default="", server_default="")
    failed: Mapped[str] = mapped_column(Text, default="", server_default="")
    carry_over: Mapped[str] = mapped_column(Text, default="", server_default="")
    next_week_plan: Mapped[str] = mapped_column(Text, default="", server_default="")
