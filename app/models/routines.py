"""routines: Routine with ordered steps and a daily run (spec §3.6, §4)."""

import datetime as dt

from sqlalchemy import Boolean, Column, Date, ForeignKey, Integer, String, Table, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

routine_run_steps = Table(
    "routine_run_steps",
    Base.metadata,
    Column("run_id", ForeignKey("routine_runs.id", ondelete="CASCADE"), primary_key=True),
    Column("step_id", ForeignKey("routine_steps.id", ondelete="CASCADE"), primary_key=True),
)


class Routine(Base):
    __tablename__ = "routines"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    icon: Mapped[str] = mapped_column(String(30), default="sakura", server_default="sakura")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    steps: Mapped[list["RoutineStep"]] = relationship(
        back_populates="routine", cascade="all, delete-orphan",
        order_by="(RoutineStep.order, RoutineStep.id)",
    )  # fmt: skip
    user: Mapped["User"] = relationship()  # noqa: F821

    def __str__(self) -> str:
        return self.title


class RoutineStep(Base):
    __tablename__ = "routine_steps"

    id: Mapped[int] = mapped_column(primary_key=True)
    routine_id: Mapped[int] = mapped_column(
        ForeignKey("routines.id", ondelete="CASCADE"), index=True
    )
    order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    title: Mapped[str] = mapped_column(String(150))
    habit_id: Mapped[int | None] = mapped_column(ForeignKey("habits.id", ondelete="SET NULL"))

    routine: Mapped[Routine] = relationship(back_populates="steps")

    def __str__(self) -> str:
        return self.title


class RoutineRun(Base):
    __tablename__ = "routine_runs"
    __table_args__ = (UniqueConstraint("routine_id", "date", name="uq_routine_runs_routine_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    routine_id: Mapped[int] = mapped_column(ForeignKey("routines.id", ondelete="CASCADE"))
    date: Mapped[dt.date] = mapped_column(Date)

    steps: Mapped[list[RoutineStep]] = relationship(secondary=routine_run_steps)
