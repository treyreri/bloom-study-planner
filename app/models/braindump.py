"""braindump: quick notes that can be turned into a task, goal, idea or journal entry (§3.20)."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ConvertType(StrEnum):
    task = "task"
    goal = "goal"
    idea = "idea"
    journal = "journal"


class BrainDumpItem(Base):
    __tablename__ = "braindump_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    is_processed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    converted_type: Mapped[ConvertType | None] = mapped_column(
        Enum(ConvertType, name="braindump_type", native_enum=False, create_constraint=True,
             length=10)
    )  # fmt: skip
    converted_id: Mapped[int | None] = mapped_column(Integer)
