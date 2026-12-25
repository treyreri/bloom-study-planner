"""Helpers shared by the services: related-object checks and PATCH values."""

from typing import TypeVar

from fastapi import HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models.user import User

ModelT = TypeVar("ModelT", bound=Base)


def check_related(
    db: Session, model: type[ModelT], obj_id: int | None, user: User, message: str
) -> ModelT | None:
    """A related object (subject_id, month_plan_id, …) must belong to the user, otherwise 400."""
    if obj_id is None:
        return None
    obj = db.get(model, obj_id)
    if obj is None or getattr(obj, "user_id", None) != user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=message)
    return obj


def patch_values(data: BaseModel, nullable: frozenset[str] = frozenset()) -> dict:
    """Fields sent in a PATCH; an explicit null is kept only for nullable fields."""
    return {
        key: value
        for key, value in data.model_dump(exclude_unset=True).items()
        if value is not None or key in nullable
    }


def conflict(message: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, detail=message)


def delete(db: Session, obj: Base) -> None:
    db.delete(obj)
    db.commit()
