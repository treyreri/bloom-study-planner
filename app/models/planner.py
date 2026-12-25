"""planner: MonthPlan, Task and the Quote reference table (spec §4)."""

import enum
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.garden import Flower
from app.models.study import Subject


class Priority(enum.StrEnum):
    low = "low"
    mid = "mid"
    high = "high"


class MonthPlan(Base):
    __tablename__ = "month_plans"
    __table_args__ = (
        UniqueConstraint("user_id", "year", "month", name="uq_month_plans_user_year_month"),
        CheckConstraint("month BETWEEN 1 AND 12", name="month_valid"),
        CheckConstraint(
            "final_stage IS NULL OR final_stage IN ('sprout', 'stem', 'bud', 'bloom')",
            name="final_stage_allowed",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    year: Mapped[int] = mapped_column(Integer)
    month: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(150))
    main_goal: Mapped[str] = mapped_column(Text, default="", server_default="")
    focus_goals: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    flower_id: Mapped[int | None] = mapped_column(ForeignKey("flowers.id", ondelete="SET NULL"))
    # null until the month ends; then the bouquet (stage + flower) is fixed
    final_stage: Mapped[str | None] = mapped_column(String(10))

    flower: Mapped[Flower | None] = relationship()

    def __str__(self) -> str:
        return f"{self.title} ({self.month}/{self.year})"


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        Index("ix_tasks_user_id_date", "user_id", "date"),
        Index("ix_tasks_user_id_is_done", "user_id", "is_done"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    month_plan_id: Mapped[int] = mapped_column(
        ForeignKey("month_plans.id", ondelete="CASCADE"), index=True
    )
    subject_id: Mapped[int | None] = mapped_column(ForeignKey("subjects.id", ondelete="SET NULL"))
    milestone_id: Mapped[int | None] = mapped_column(
        ForeignKey("milestones.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    date: Mapped[date] = mapped_column(Date)
    priority: Mapped[Priority] = mapped_column(
        Enum(Priority, name="task_priority", native_enum=False, create_constraint=True, length=10),
        default=Priority.mid,
        server_default=Priority.mid.value,
    )
    is_done: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    subject: Mapped[Subject | None] = relationship()
    month_plan: Mapped[MonthPlan] = relationship()
    user: Mapped["User"] = relationship()  # noqa: F821

    def __str__(self) -> str:
        return self.title


class Quote(Base):
    __tablename__ = "quotes"

    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(Text)
    author: Mapped[str] = mapped_column(String(150), default="", server_default="")

    def __str__(self) -> str:
        return self.author or self.text[:50]
