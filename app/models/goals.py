"""goals: Goal Journey — a goal split into milestones (spec §3.19, §4)."""

import datetime as dt
import enum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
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
    __table_args__ = (
        # a measurable goal needs a start and a target that differ (no zero denominator)
        CheckConstraint("initial IS NULL OR target IS NULL OR initial <> target",
                        name="initial_differs_from_target"),
    )  # fmt: skip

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
    # v5.0: «Долгосрочные» tab, independent of months; may span several years
    long_term: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    # v5.0: measurable goal — progress from the values instead of milestones
    initial: Mapped[float | None] = mapped_column(Float)
    current: Mapped[float | None] = mapped_column(Float)
    target: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(30), default="", server_default="")

    @property
    def is_measurable(self) -> bool:
        return self.initial is not None and self.target is not None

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
