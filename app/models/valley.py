"""Activity streak and Starlight Valley (spec §3.24, §4)."""

import datetime as dt
import enum

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.worlds import Decor


class ActivityEvent(enum.StrEnum):
    task = "task"
    habit = "habit"
    routine = "routine"
    pomodoro = "pomodoro"
    focus = "focus"
    journal = "journal"
    reflection = "reflection"
    milestone = "milestone"


class ObjectKind(enum.StrEnum):
    secret = "secret"
    creature = "creature"
    interactive = "interactive"
    decor_spot = "decor_spot"


class ActivityDay(Base):
    """One row per user and day with meaningful activity; written only by the server."""

    __tablename__ = "activity_days"
    __table_args__ = (UniqueConstraint("user_id", "date", name="uq_activity_days_user_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    date: Mapped[dt.date] = mapped_column(Date)
    first_event: Mapped[ActivityEvent] = mapped_column(
        Enum(ActivityEvent, name="activity_event", native_enum=False, create_constraint=True,
             length=12),
    )  # fmt: skip
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class GameWorld(Base):
    __tablename__ = "game_worlds"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    title: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    background: Mapped[str] = mapped_column(String(255), default="", server_default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    territories: Mapped[list["Territory"]] = relationship(
        back_populates="world", order_by="(Territory.order, Territory.id)"
    )

    def __str__(self) -> str:
        return self.title


class Territory(Base):
    """`unlock_rule`: {"type": "activity_streak", "days": 30} (parsed by services/valley.py)."""

    __tablename__ = "territories"
    __table_args__ = (UniqueConstraint("world_id", "code", name="uq_territories_world_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    world_id: Mapped[int] = mapped_column(ForeignKey("game_worlds.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(50))
    title: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    background: Mapped[str] = mapped_column(String(255), default="", server_default="")
    map_x: Mapped[int] = mapped_column(Integer, default=50, server_default="50")
    map_y: Mapped[int] = mapped_column(Integer, default=50, server_default="50")
    unlock_rule: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    world: Mapped[GameWorld] = relationship(back_populates="territories")
    objects: Mapped[list["WorldObject"]] = relationship(order_by="WorldObject.id")

    def __str__(self) -> str:
        return self.title


class UserTerritory(Base):
    __tablename__ = "user_territories"
    __table_args__ = (
        UniqueConstraint("user_id", "territory_id", name="uq_user_territories_user_territory"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    territory_id: Mapped[int] = mapped_column(ForeignKey("territories.id", ondelete="CASCADE"))
    unlocked_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    streak_at_unlock: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class WorldObject(Base):
    """A secret, creature, interactive object or decor spot; positions in percent of the scene."""

    __tablename__ = "world_objects"

    id: Mapped[int] = mapped_column(primary_key=True)
    territory_id: Mapped[int] = mapped_column(
        ForeignKey("territories.id", ondelete="CASCADE"), index=True
    )
    code: Mapped[str] = mapped_column(String(50))
    kind: Mapped[ObjectKind] = mapped_column(
        Enum(ObjectKind, name="object_kind", native_enum=False, create_constraint=True, length=12),
    )
    title: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    image: Mapped[str] = mapped_column(String(255), default="", server_default="")
    pos_x: Mapped[int] = mapped_column(Integer)
    pos_y: Mapped[int] = mapped_column(Integer)
    hit_radius: Mapped[int] = mapped_column(Integer, default=6, server_default="6")
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    reward_decor_id: Mapped[int | None] = mapped_column(
        ForeignKey("decors.id", ondelete="SET NULL")
    )

    reward_decor: Mapped[Decor | None] = relationship()

    def __str__(self) -> str:
        return self.title


class UserWorldObject(Base):
    __tablename__ = "user_world_objects"
    __table_args__ = (
        UniqueConstraint("user_id", "object_id", name="uq_user_world_objects_user_object"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    object_id: Mapped[int] = mapped_column(ForeignKey("world_objects.id", ondelete="CASCADE"))
    found_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    state: Mapped[dict | None] = mapped_column(JSONB)
