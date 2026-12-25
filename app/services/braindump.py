"""Brain Dump (§3.20): quick notes and their conversion into a task, goal, idea or journal entry."""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutils import local_today
from app.models.braindump import BrainDumpItem, ConvertType
from app.models.goals import Goal
from app.models.journal import JournalEntry
from app.models.planner import Task
from app.models.user import User
from app.models.wishlist import WishItem
from app.schemas.braindump import BrainDumpConvert, BrainDumpCreate, BrainDumpUpdate
from app.services import planner

URLS = {
    ConvertType.task: "/tasks/",
    ConvertType.goal: "/goals/{id}/",
    ConvertType.idea: "/wishlist/",
    ConvertType.journal: "/diary/entry/{id}/",
}


def list_items(db: Session, user: User) -> list[BrainDumpItem]:
    return list(
        db.scalars(
            select(BrainDumpItem)
            .where(BrainDumpItem.user_id == user.id)
            .order_by(BrainDumpItem.is_processed, BrainDumpItem.created_at.desc())
        )
    )


def create_item(db: Session, user: User, data: BrainDumpCreate) -> BrainDumpItem:
    item = BrainDumpItem(user_id=user.id, text=data.text.strip())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_item(db: Session, item: BrainDumpItem, data: BrainDumpUpdate) -> BrainDumpItem:
    if data.text:
        item.text = data.text.strip()
    db.commit()
    db.refresh(item)
    return item


def _create_goal(db: Session, user: User, title: str, text: str) -> int:
    goal = Goal(user_id=user.id, title=title, description=text if text != title else "",
                start_date=local_today())  # fmt: skip
    db.add(goal)
    db.flush()
    return goal.id


def convert(db: Session, user: User, item: BrainDumpItem, data: BrainDumpConvert) -> dict:
    """Create the object, mark the note as processed and keep a link to the new object."""
    if item.is_processed:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Запись уже обработана.")
    title = (data.title or item.text).strip()[:200]
    if data.type is ConvertType.task:
        plan = planner.get_or_create_month_plan(db, user, data.date)
        obj = Task(user_id=user.id, month_plan_id=plan.id, title=title, date=data.date,
                   priority=data.priority,
                   description=item.text if item.text != title else "")  # fmt: skip
        db.add(obj)
        db.flush()
        new_id = obj.id
    elif data.type is ConvertType.goal:
        new_id = _create_goal(db, user, title, item.text)
    elif data.type is ConvertType.idea:
        obj = WishItem(
            user_id=user.id,
            title=title,
            category=data.category,
            description=item.text if item.text != title else "",
            date=local_today(),
        )
        db.add(obj)
        db.flush()
        new_id = obj.id
    else:
        obj = JournalEntry(user_id=user.id, title=title, text=item.text, date=local_today())
        db.add(obj)
        db.flush()
        new_id = obj.id
    item.is_processed = True
    item.converted_type = data.type
    item.converted_id = new_id
    db.commit()
    db.refresh(item)
    return {"item": item, "type": data.type, "id": new_id,
            "url": URLS[data.type].format(id=new_id)}  # fmt: skip
