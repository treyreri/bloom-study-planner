"""Wishlist (§3.21)."""

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutils import local_today
from app.models.user import User
from app.models.wishlist import WishItem, WishStatus
from app.schemas.wishlist import WishCreate, WishDone, WishFilters, WishUpdate
from app.services import events, files
from app.services.common import patch_values


def list_wishes(db: Session, user: User, filters: WishFilters) -> list[WishItem]:
    query = select(WishItem).where(WishItem.user_id == user.id)
    if filters.category:
        query = query.where(WishItem.category == filters.category)
    if filters.status:
        query = query.where(WishItem.status == filters.status)
    return list(
        db.scalars(query.order_by(WishItem.status, WishItem.date.desc(), WishItem.id.desc()))
    )


def create_wish(db: Session, user: User, data: WishCreate) -> WishItem:
    values = data.model_dump()
    values["date"] = values["date"] or local_today()
    wish = WishItem(user_id=user.id, **values)
    db.add(wish)
    db.commit()
    db.refresh(wish)
    events.emit(db, user, "wish")
    return wish


def update_wish(db: Session, wish: WishItem, data: WishUpdate) -> WishItem:
    values = patch_values(data)
    if values.get("status") is WishStatus.active:
        wish.done_at = None
    elif values.get("status") is WishStatus.done and wish.done_at is None:
        wish.done_at = local_today()
    for key, value in values.items():
        setattr(wish, key, value)
    db.commit()
    db.refresh(wish)
    return wish


def mark_done(db: Session, wish: WishItem, data: WishDone) -> WishItem:
    wish.status = WishStatus.done
    wish.done_at = data.done_at or local_today()
    db.commit()
    db.refresh(wish)
    return wish


async def set_image(db: Session, wish: WishItem, upload: UploadFile) -> WishItem:
    path = await files.save_image(upload, "wishlist")
    old, wish.image_path = wish.image_path, path
    db.commit()
    db.refresh(wish)
    files.delete(old)
    return wish


def delete_wish(db: Session, wish: WishItem) -> None:
    path = wish.image_path
    db.delete(wish)
    db.commit()
    files.delete(path)
