"""Garden worlds, decorations, season collections and Memory Corner (spec §3.10–3.12, §3.18, §4)."""

import datetime as dt
import enum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.garden import Flower, Season

season_collection_decors = Table(
    "season_collection_decors",
    Base.metadata,
    Column("collection_id", ForeignKey("season_collections.id", ondelete="CASCADE"),
           primary_key=True),
    Column("decor_id", ForeignKey("decors.id", ondelete="CASCADE"), primary_key=True),
)  # fmt: skip

world_flowers = Table(
    "world_flowers",
    Base.metadata,
    Column("world_id", ForeignKey("garden_worlds.id", ondelete="CASCADE"), primary_key=True),
    Column("flower_id", ForeignKey("flowers.id", ondelete="CASCADE"), primary_key=True),
)


class DecorKind(enum.StrEnum):
    regular = "regular"
    memory = "memory"


class Decor(Base):
    """Reference table of decorations (§6.5); `image` is the sprite address."""

    __tablename__ = "decors"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    title: Mapped[str] = mapped_column(String(100))
    image: Mapped[str] = mapped_column(String(255))
    kind: Mapped[DecorKind] = mapped_column(
        Enum(DecorKind, name="decor_kind", native_enum=False, create_constraint=True, length=10),
        default=DecorKind.regular,
        server_default=DecorKind.regular.value,
    )
    season_id: Mapped[int | None] = mapped_column(ForeignKey("seasons.id", ondelete="SET NULL"))

    def __str__(self) -> str:
        return self.title


class SeasonCollection(Base):
    __tablename__ = "season_collections"

    id: Mapped[int] = mapped_column(primary_key=True)
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(100))

    season: Mapped[Season] = relationship()
    decors: Mapped[list[Decor]] = relationship(secondary=season_collection_decors,
                                               order_by=Decor.id)  # fmt: skip

    def __str__(self) -> str:
        return self.title


class GardenWorld(Base):
    """Reference table; `unlock_rule` is set by the administrator, e.g. bouquets ≥ 2."""

    __tablename__ = "garden_worlds"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    theme: Mapped[str] = mapped_column(String(40), unique=True)
    background: Mapped[str] = mapped_column(String(255), default="", server_default="")
    season_id: Mapped[int | None] = mapped_column(ForeignKey("seasons.id", ondelete="SET NULL"))
    unlock_rule: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    flowers: Mapped[list[Flower]] = relationship(secondary=world_flowers, order_by=Flower.order)

    def __str__(self) -> str:
        return self.title


class UserWorld(Base):
    __tablename__ = "user_worlds"
    __table_args__ = (UniqueConstraint("user_id", "world_id", name="uq_user_worlds_user_world"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    world_id: Mapped[int] = mapped_column(ForeignKey("garden_worlds.id", ondelete="CASCADE"))
    unlocked_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class UserDecor(Base):
    """A decoration in the user's inventory; placed in a world at (pos_x, pos_y) in percent."""

    __tablename__ = "user_decors"
    __table_args__ = (
        CheckConstraint("pos_x BETWEEN 0 AND 100 AND pos_y BETWEEN 0 AND 100", name="pos_valid"),
        CheckConstraint("world_id IS NULL OR territory_id IS NULL", name="one_place"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    decor_id: Mapped[int] = mapped_column(ForeignKey("decors.id", ondelete="CASCADE"))
    obtained_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    source: Mapped[str] = mapped_column(String(100), default="", server_default="")
    world_id: Mapped[int | None] = mapped_column(
        ForeignKey("garden_worlds.id", ondelete="SET NULL")
    )
    # a Starlight Valley territory (stage 10); at most one of world_id / territory_id is set
    territory_id: Mapped[int | None] = mapped_column(
        ForeignKey("territories.id", ondelete="SET NULL")
    )
    pos_x: Mapped[int] = mapped_column(Integer, default=50, server_default="50")
    pos_y: Mapped[int] = mapped_column(Integer, default=50, server_default="50")
    is_placed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    decor: Mapped[Decor] = relationship(lazy="joined")
    memories: Mapped[list["MemoryLink"]] = relationship(cascade="all, delete-orphan")


class MemoryLink(Base):
    __tablename__ = "memory_links"
    __table_args__ = (
        UniqueConstraint("user_decor_id", "entry_id", name="uq_memory_links_decor_entry"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_decor_id: Mapped[int] = mapped_column(ForeignKey("user_decors.id", ondelete="CASCADE"))
    entry_id: Mapped[int] = mapped_column(ForeignKey("journal_entries.id", ondelete="CASCADE"))

    entry: Mapped["JournalEntry"] = relationship()  # noqa: F821
