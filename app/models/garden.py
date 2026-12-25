"""garden: reference tables Season and Flower (spec §4). Worlds and decor: models/worlds.py."""

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

SEASON_NAMES = ("winter", "spring", "summer", "autumn")
FLOWER_CODES = (
    "sakura", "blossom", "lily-pink", "orchid", "hydrangea", "cosmos", "eustoma", "gerbera",
)  # fmt: skip
STAGES = ("sprout", "stem", "bud", "bloom")


class Season(Base):
    __tablename__ = "seasons"
    __table_args__ = (
        CheckConstraint("name IN ('winter', 'spring', 'summer', 'autumn')", name="name_allowed"),
        CheckConstraint("start_month BETWEEN 1 AND 12 AND end_month BETWEEN 1 AND 12",
                        name="months_valid"),
    )  # fmt: skip

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(20), unique=True)
    start_month: Mapped[int] = mapped_column(Integer)
    end_month: Mapped[int] = mapped_column(Integer)  # winter: 12 → 2 wraps around the year

    def contains(self, month: int) -> bool:
        if self.start_month <= self.end_month:
            return self.start_month <= month <= self.end_month
        return month >= self.start_month or month <= self.end_month

    def __str__(self) -> str:
        return self.name


class Flower(Base):
    __tablename__ = "flowers"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    title: Mapped[str] = mapped_column(String(100))
    season_id: Mapped[int | None] = mapped_column(ForeignKey("seasons.id", ondelete="SET NULL"))
    sprite_sprout: Mapped[str] = mapped_column(String(255))
    sprite_stem: Mapped[str] = mapped_column(String(255))
    sprite_bud: Mapped[str] = mapped_column(String(255))
    sprite_bloom: Mapped[str] = mapped_column(String(255))
    order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    season: Mapped[Season | None] = relationship()

    @property
    def season_name(self) -> str | None:
        return self.season.name if self.season else None

    def sprite(self, stage: str) -> str:
        return getattr(self, f"sprite_{stage}")

    def __str__(self) -> str:
        return self.title
