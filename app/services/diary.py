"""Weekly reflections (spec §3.15). Journal comes in stage 7."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.diary import WeeklyReflection
from app.models.user import User
from app.schemas.diary import ReflectionCreate, ReflectionUpdate
from app.services import events
from app.services.common import conflict, patch_values

DUPLICATE_WEEK = "Рефлексия за эту неделю уже есть."


def list_reflections(db: Session, user: User) -> list[WeeklyReflection]:
    return list(
        db.scalars(
            select(WeeklyReflection)
            .where(WeeklyReflection.user_id == user.id)
            .order_by(WeeklyReflection.week_start.desc())
        )
    )


def _save(db: Session, reflection: WeeklyReflection) -> WeeklyReflection:
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise conflict(DUPLICATE_WEEK) from error
    db.refresh(reflection)
    return reflection


def create_reflection(db: Session, user: User, data: ReflectionCreate) -> WeeklyReflection:
    reflection = WeeklyReflection(user_id=user.id, **data.model_dump())
    db.add(reflection)
    reflection = _save(db, reflection)
    events.emit(db, user, "reflection")
    return reflection


def update_reflection(
    db: Session, reflection: WeeklyReflection, data: ReflectionUpdate
) -> WeeklyReflection:
    for key, value in patch_values(data).items():
        setattr(reflection, key, value)
    return _save(db, reflection)
