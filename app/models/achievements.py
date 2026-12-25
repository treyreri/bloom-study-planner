"""Achievements: reference table and the ones a user earned (spec §3.13, §4)."""

import datetime as dt
import enum

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.worlds import Decor


class AchievementCategory(enum.StrEnum):
    garden = "garden"
    collection = "collection"
    memory = "memory"
    goal = "goal"
    comeback = "comeback"
    season = "season"


class Achievement(Base):
    """`rule`: {"metric": "journal_entries", "count": 10} or {"event": "comeback"}."""

    __tablename__ = "achievements"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    title: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    icon: Mapped[str] = mapped_column(String(255))
    category: Mapped[AchievementCategory] = mapped_column(
        Enum(AchievementCategory, name="achievement_category", native_enum=False,
             create_constraint=True, length=12),
    )  # fmt: skip
    rule: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    reward_decor_id: Mapped[int | None] = mapped_column(
        ForeignKey("decors.id", ondelete="SET NULL")
    )
    season_id: Mapped[int | None] = mapped_column(ForeignKey("seasons.id", ondelete="SET NULL"))

    reward_decor: Mapped[Decor | None] = relationship()

    def __str__(self) -> str:
        return self.title


class UserAchievement(Base):
    __tablename__ = "user_achievements"
    __table_args__ = (
        UniqueConstraint("user_id", "achievement_id", name="uq_user_achievements_user_achievement"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    achievement_id: Mapped[int] = mapped_column(ForeignKey("achievements.id", ondelete="CASCADE"))
    earned_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    achievement: Mapped[Achievement] = relationship(lazy="joined")
