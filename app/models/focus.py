"""focus: PomodoroSession of the study timer and FocusSession of Focus Mode (spec §4)."""

import enum
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Index, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.study import Subject


class PomodoroSession(Base):
    __tablename__ = "pomodoro_sessions"
    __table_args__ = (
        CheckConstraint("duration_min > 0", name="duration_positive"),
        Index("ix_pomodoro_sessions_user_id_started_at", "user_id", "started_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    subject_id: Mapped[int | None] = mapped_column(ForeignKey("subjects.id", ondelete="SET NULL"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    duration_min: Mapped[int] = mapped_column(Integer)

    subject: Mapped[Subject | None] = relationship()


class FocusStatus(enum.StrEnum):
    active = "active"
    paused = "paused"
    finished = "finished"


class FocusSession(Base):
    __tablename__ = "focus_sessions"
    __table_args__ = (
        CheckConstraint("planned_min > 0", name="planned_positive"),
        Index("ix_focus_sessions_user_id_started_at", "user_id", "started_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # kept when the task is deleted, so the time stays in the statistics
    task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id", ondelete="SET NULL"))
    planned_min: Mapped[int] = mapped_column(Integer)
    actual_min: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paused_total_sec: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    status: Mapped[FocusStatus] = mapped_column(
        Enum(
            FocusStatus, name="focus_status", native_enum=False, create_constraint=True, length=10
        ),
        default=FocusStatus.active,
        server_default=FocusStatus.active.value,
    )

    task: Mapped["Task | None"] = relationship()  # noqa: F821
