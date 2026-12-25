"""goals: Goal Journey — a goal split into milestones (spec §3.19, §4)."""

import datetime as dt
import enum

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class GoalStatus(enum.StrEnum):
    active = "active"
    done = "done"


class MilestoneStatus(enum.StrEnum):
    todo = "todo"
    in_progress = "in_progress"
    done = "done"


class Goal(Base):
    __tablename__ = "goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    start_date: Mapped[dt.date] = mapped_column(Date)
    due_date: Mapped[dt.date | None] = mapped_column(Date)
    status: Mapped[GoalStatus] = mapped_column(
        Enum(GoalStatus, name="goal_status", native_enum=False, create_constraint=True, length=10),
        default=GoalStatus.active,
        server_default=GoalStatus.active.value,
    )
    month_plan_id: Mapped[int | None] = mapped_column(
        ForeignKey("month_plans.id", ondelete="SET NULL")
    )
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    milestones: Mapped[list["Milestone"]] = relationship(
        back_populates="goal",
        cascade="all, delete-orphan",
        order_by="(Milestone.order, Milestone.id)",
    )
    user: Mapped["User"] = relationship()  # noqa: F821

    def __str__(self) -> str:
        return self.title


class Milestone(Base):
    __tablename__ = "milestones"

    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("goals.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    start_date: Mapped[dt.date | None] = mapped_column(Date)
    due_date: Mapped[dt.date | None] = mapped_column(Date)
    status: Mapped[MilestoneStatus] = mapped_column(
        Enum(MilestoneStatus, name="milestone_status", native_enum=False, create_constraint=True,
             length=12),
        default=MilestoneStatus.todo,
        server_default=MilestoneStatus.todo.value,
    )  # fmt: skip
    notes: Mapped[str] = mapped_column(Text, default="", server_default="")
    order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    goal: Mapped[Goal] = relationship(back_populates="milestones")

    def __str__(self) -> str:
        return self.title
