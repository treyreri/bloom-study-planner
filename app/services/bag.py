"""What to bring (spec §3.14): things of every class of a date, merged by normalized title.

The list is computed on every request from the schedule, so a schedule change is reflected
at once; marks («Уже в сумке») and one-off items are stored per date in BagItem, so they never
move to another week. Marks of things that left the list are kept but not shown.
"""

import re
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.bag import BagItem, SubjectItem
from app.models.study import ScheduleSlot, Subject
from app.models.user import User
from app.schemas.bag import BagChange


def normalize(title: str) -> str:
    """«Ноутбук» and « ноутбук » are one thing: spaces collapsed, case folded."""
    return re.sub(r"\s+", " ", title).strip().casefold()


def clean(title: str) -> str:
    return re.sub(r"\s+", " ", title).strip()


# --- subject items ----------------------------------------------------------------------


def list_items(db: Session, subject: Subject) -> list[SubjectItem]:
    return list(
        db.scalars(
            select(SubjectItem).where(SubjectItem.subject_id == subject.id).order_by(SubjectItem.id)
        )
    )


def add_item(db: Session, subject: Subject, title: str) -> SubjectItem:
    title = clean(title)
    if not title:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Укажите название вещи.")
    item = SubjectItem(subject_id=subject.id, title=title)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def get_item_or_404(db: Session, subject: Subject, item_id: int) -> SubjectItem:
    item = db.get(SubjectItem, item_id)
    if item is None or item.subject_id != subject.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Не найдено.")
    return item


# --- the bag of a date ------------------------------------------------------------------


def _states(db: Session, user: User, day: date) -> dict[str, BagItem]:
    rows = db.scalars(select(BagItem).where(BagItem.user_id == user.id, BagItem.date == day))
    return {row.normalized_title: row for row in rows}


def _computed(db: Session, user: User, day: date) -> tuple[bool, dict[str, dict]]:
    """{key: {title, subjects}} for the classes of the weekday (Sunday has none)."""
    weekday = day.weekday()
    slots = db.scalars(
        select(ScheduleSlot)
        .where(ScheduleSlot.user_id == user.id, ScheduleSlot.weekday == weekday)
        .order_by(ScheduleSlot.start_time, ScheduleSlot.id)
    ).all()  # fmt: skip
    subjects: list[Subject] = []
    for slot in slots:
        if slot.subject not in subjects:
            subjects.append(slot.subject)
    items: dict[str, dict] = {}
    if subjects:
        rows = db.scalars(
            select(SubjectItem)
            .where(SubjectItem.subject_id.in_([s.id for s in subjects]))
            .order_by(SubjectItem.id)
        ).all()  # fmt: skip
        by_subject = {s.id: s for s in subjects}
        for subject in subjects:
            for row in (r for r in rows if r.subject_id == subject.id):
                entry = items.setdefault(normalize(row.title), {"title": row.title, "subjects": []})
                brief = by_subject[row.subject_id]
                if all(s["id"] != brief.id for s in entry["subjects"]):
                    entry["subjects"].append(
                        {"id": brief.id, "name": brief.name, "color": brief.color}
                    )
    return bool(slots), items


def bag(db: Session, user: User, day: date) -> dict:
    has_classes, items = _computed(db, user, day)
    states = _states(db, user, day)
    entries = [
        {"title": entry["title"], "key": key, "subjects": entry["subjects"],
         "packed": bool(states.get(key) and states[key].packed), "is_extra": False}
        for key, entry in items.items()
    ]  # fmt: skip
    entries += [
        {"title": row.display_title, "key": key, "subjects": [], "packed": row.packed,
         "is_extra": True}
        for key, row in states.items() if row.is_extra and key not in items
    ]  # fmt: skip
    return {"date": day, "has_classes": has_classes, "items": entries}


def change(db: Session, user: User, day: date, data: BagChange) -> dict:
    """Only marks and one-off items change here; the subject lists are edited per subject."""
    title, key = clean(data.title), normalize(data.title)
    if not key:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Укажите название вещи.")
    _, items = _computed(db, user, day)
    row = _states(db, user, day).get(key)
    if data.extra == "add":
        if key in items or (row and row.is_extra):
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Эта вещь уже есть в списке.")
        if row is None:
            row = BagItem(user_id=user.id, date=day, normalized_title=key)
            db.add(row)
        row.display_title, row.is_extra, row.packed = title, True, bool(data.packed)
    elif data.extra == "remove":
        if row is None or not row.is_extra:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Такой вещи нет в списке.")
        db.delete(row)
    elif data.packed is not None:
        if key not in items and not (row and row.is_extra):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Такой вещи нет в списке.")
        if row is None:
            row = BagItem(user_id=user.id, date=day, normalized_title=key,
                          display_title=items[key]["title"], is_extra=False)  # fmt: skip
            db.add(row)
        row.packed = data.packed
    else:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Нечего менять.")
    db.commit()
    return bag(db, user, day)
