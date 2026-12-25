"""Subjects, deadlines and the weekly schedule (spec §3.4)."""

from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.timeutils import local_today
from app.models.study import Deadline, ScheduleSlot, Subject
from app.models.user import User
from app.schemas.study import (
    DeadlineCreate,
    DeadlineUpdate,
    ScheduleSlotCreate,
    ScheduleSlotUpdate,
    SubjectCreate,
    SubjectUpdate,
)
from app.services.common import check_related, conflict, patch_values

UPCOMING_LIMIT = 3
FOREIGN_SUBJECT = "Нельзя использовать чужой предмет."


# --- subjects -----------------------------------------------------------------


def list_subjects(db: Session, user: User) -> list[Subject]:
    return list(
        db.scalars(select(Subject).where(Subject.user_id == user.id).order_by(Subject.name))
    )


def _check_name_free(db: Session, user: User, name: str, exclude_id: int | None = None) -> None:
    query = select(Subject.id).where(
        Subject.user_id == user.id, func.lower(Subject.name) == name.lower()
    )
    if exclude_id is not None:
        query = query.where(Subject.id != exclude_id)
    if db.scalar(query):
        raise conflict("Предмет с таким названием уже есть.")


def create_subject(db: Session, user: User, data: SubjectCreate) -> Subject:
    _check_name_free(db, user, data.name)
    subject = Subject(user_id=user.id, **data.model_dump())
    db.add(subject)
    db.commit()
    db.refresh(subject)
    return subject


def update_subject(db: Session, user: User, subject: Subject, data: SubjectUpdate) -> Subject:
    values = patch_values(data)
    if "name" in values:
        _check_name_free(db, user, values["name"], exclude_id=subject.id)
    for key, value in values.items():
        setattr(subject, key, value)
    db.commit()
    db.refresh(subject)
    return subject


# --- deadlines ----------------------------------------------------------------


def list_deadlines(db: Session, user: User) -> list[Deadline]:
    return list(
        db.scalars(
            select(Deadline)
            .where(Deadline.user_id == user.id)
            .order_by(Deadline.due_date, Deadline.id)
        )
    )


def upcoming_deadlines(db: Session, user: User, today: date | None = None) -> list[dict]:
    """The next 3 deadlines from today with the number of days left."""
    today = today or local_today()
    deadlines = db.scalars(
        select(Deadline)
        .where(Deadline.user_id == user.id, Deadline.due_date >= today)
        .order_by(Deadline.due_date, Deadline.id)
        .limit(UPCOMING_LIMIT)
    ).all()
    return [
        {
            "id": d.id, "subject_id": d.subject_id, "subject": d.subject, "title": d.title,
            "kind": d.kind, "due_date": d.due_date, "days_left": (d.due_date - today).days,
        }
        for d in deadlines
    ]  # fmt: skip


def create_deadline(db: Session, user: User, data: DeadlineCreate) -> Deadline:
    check_related(db, Subject, data.subject_id, user, FOREIGN_SUBJECT)
    deadline = Deadline(user_id=user.id, **data.model_dump())
    db.add(deadline)
    db.commit()
    db.refresh(deadline)
    return deadline


def update_deadline(db: Session, user: User, deadline: Deadline, data: DeadlineUpdate) -> Deadline:
    values = patch_values(data)
    if "subject_id" in values:
        check_related(db, Subject, values["subject_id"], user, FOREIGN_SUBJECT)
    for key, value in values.items():
        setattr(deadline, key, value)
    db.commit()
    db.refresh(deadline)
    return deadline


# --- schedule -----------------------------------------------------------------


def list_slots(db: Session, user: User) -> list[ScheduleSlot]:
    return list(
        db.scalars(
            select(ScheduleSlot)
            .where(ScheduleSlot.user_id == user.id)
            .order_by(ScheduleSlot.weekday, ScheduleSlot.start_time)
        )
    )


def create_slot(db: Session, user: User, data: ScheduleSlotCreate) -> ScheduleSlot:
    check_related(db, Subject, data.subject_id, user, FOREIGN_SUBJECT)
    slot = ScheduleSlot(user_id=user.id, **data.model_dump())
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return slot


def update_slot(
    db: Session, user: User, slot: ScheduleSlot, data: ScheduleSlotUpdate
) -> ScheduleSlot:
    values = patch_values(data)
    if "subject_id" in values:
        check_related(db, Subject, values["subject_id"], user, FOREIGN_SUBJECT)
    start = values.get("start_time", slot.start_time)
    end = values.get("end_time", slot.end_time)
    if start >= end:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, detail="Начало пары должно быть раньше конца."
        )
    for key, value in values.items():
        setattr(slot, key, value)
    db.commit()
    db.refresh(slot)
    return slot
