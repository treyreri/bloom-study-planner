"""Writing (spec §3.13): prompts from the shared set and own ones, drawn without repeats;
entries per language with a revision for conflicts between tabs."""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutils import utc_now
from app.models.learning import Language
from app.models.user import User
from app.models.writing import WritingEntry
from app.schemas.writing import WritingCreate, WritingUpdate
from app.services.common import conflict, patch_values

NOT_FOUND = "Не найдено."
FOREIGN_LANGUAGE = "Словарь не найден."
STALE = "Запись уже изменена в другой вкладке. Скопируйте свой текст и обновите запись."


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)


def own_language(db: Session, language_id: int, user: User) -> Language:
    language = db.get(Language, language_id)
    if language is None or language.user_id != user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=FOREIGN_LANGUAGE)
    return language


# --- entries ----------------------------------------------------------------------------


def get_entry_or_404(db: Session, entry_id: int, user: User) -> WritingEntry:
    entry = db.scalar(
        select(WritingEntry)
        .join(Language)
        .where(WritingEntry.id == entry_id, Language.user_id == user.id)
    )
    if entry is None:
        raise _not_found()
    return entry


def list_entries(
    db: Session, user: User, language_id: int | None = None, status_: str | None = None
) -> list[WritingEntry]:
    query = select(WritingEntry).join(Language).where(Language.user_id == user.id)
    if language_id is not None:
        query = query.where(WritingEntry.language_id == language_id)
    if status_:
        query = query.where(WritingEntry.status == status_)
    return list(db.scalars(query.order_by(WritingEntry.updated_at.desc(), WritingEntry.id.desc())))


def create_entry(db: Session, user: User, data: WritingCreate) -> WritingEntry:
    own_language(db, data.language_id, user)
    now = utc_now()
    entry = WritingEntry(**data.model_dump(), revision=1, created_at=now, updated_at=now)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def update_entry(db: Session, entry: WritingEntry, data: WritingUpdate) -> WritingEntry:
    """Saves only over the revision the client saw; otherwise 409 and nothing changes."""
    values = patch_values(data, nullable=frozenset({"prompt_snapshot"}))
    expected = values.pop("revision")
    locked = db.scalar(select(WritingEntry).where(WritingEntry.id == entry.id).with_for_update())
    if locked.revision != expected:
        db.rollback()
        raise conflict(STALE)
    for key, value in values.items():
        setattr(locked, key, value)
    locked.revision += 1
    locked.updated_at = utc_now()
    db.commit()
    db.refresh(locked)
    return locked
