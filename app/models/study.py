"""study: Subject, Deadline, ScheduleSlot (spec §4)."""

import enum
from datetime import date, time

from sqlalchemy import (
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Integer,
    String,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class DeadlineKind(enum.StrEnum):
    exam = "exam"
    test = "test"
    coursework = "coursework"
    homework = "homework"


class Subject(Base):
    __tablename__ = "subjects"
    # ported from Django: one name per user
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_subjects_user_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    color: Mapped[str] = mapped_column(String(20), default="#FF0080", server_default="#FF0080")
    teacher: Mapped[str] = mapped_column(String(150), default="", server_default="")
    room: Mapped[str] = mapped_column(String(50), default="", server_default="")

    def __str__(self) -> str:
        return self.name


class Deadline(Base):
    __tablename__ = "deadlines"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    kind: Mapped[DeadlineKind] = mapped_column(
        Enum(DeadlineKind, name="deadline_kind", native_enum=False, create_constraint=True,
             length=20)
    )  # fmt: skip
    due_date: Mapped[date] = mapped_column(Date)

    subject: Mapped[Subject] = relationship()

    def __str__(self) -> str:
        return self.title


class ScheduleSlot(Base):
    __tablename__ = "schedule_slots"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 5", name="weekday_valid"),
        CheckConstraint("start_time < end_time", name="start_before_end"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"))
    weekday: Mapped[int] = mapped_column(Integer)  # 0 = Monday … 5 = Saturday
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)

    subject: Mapped[Subject] = relationship()
