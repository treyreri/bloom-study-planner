"""Memory Garden (§3.16), «В этот день» (§3.17), tags and the archive."""

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import extract, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.timeutils import local_today
from app.models.journal import JournalEntry, JournalPhoto, Tag, journal_entry_tags
from app.models.user import User
from app.schemas.journal import JournalCreate, JournalFilters, JournalUpdate, TagCreate, TagUpdate
from app.services import events, files
from app.services.common import conflict, patch_values

MAX_PHOTOS = 10
RELATED_LIMIT = 6


def _entries(user: User):
    return (
        select(JournalEntry)
        .where(JournalEntry.user_id == user.id)
        .options(selectinload(JournalEntry.photos), selectinload(JournalEntry.tags))
    )


def list_entries(db: Session, user: User, filters: JournalFilters) -> list[JournalEntry]:
    query = _entries(user)
    if filters.search:
        pattern = f"%{filters.search.strip()}%"
        tagged = (
            select(journal_entry_tags.c.entry_id)
            .join(Tag, Tag.id == journal_entry_tags.c.tag_id)
            .where(Tag.user_id == user.id, Tag.name.ilike(pattern))
        )
        query = query.where(
            or_(
                JournalEntry.title.ilike(pattern),
                JournalEntry.text.ilike(pattern),
                JournalEntry.id.in_(tagged),
            )
        )
    if filters.tag:
        query = query.where(JournalEntry.tags.any(func.lower(Tag.name) == filters.tag.lower()))
    if filters.year:
        query = query.where(extract("year", JournalEntry.date) == filters.year)
    if filters.month:
        query = query.where(extract("month", JournalEntry.date) == filters.month)
    if filters.mood:
        query = query.where(JournalEntry.mood == filters.mood)
    return list(db.scalars(query.order_by(JournalEntry.date.desc(), JournalEntry.id.desc())))


def _tags(db: Session, user: User, names: list[str]) -> list[Tag]:
    """Existing tags by name (case-insensitive), new ones are created."""
    if not names:
        return []
    lowered = [n.lower() for n in names]
    query = select(Tag).where(Tag.user_id == user.id, func.lower(Tag.name).in_(lowered))
    existing = {t.name.lower(): t for t in db.scalars(query)}
    result = []
    for name in names:
        tag = existing.get(name.lower())
        if tag is None:
            tag = Tag(user_id=user.id, name=name)
            db.add(tag)
            existing[name.lower()] = tag
        result.append(tag)
    return result


def create_entry(db: Session, user: User, data: JournalCreate) -> JournalEntry:
    values = data.model_dump(exclude={"tags"})
    values["date"] = values["date"] or local_today()
    entry = JournalEntry(user_id=user.id, **values)
    entry.tags = _tags(db, user, data.tags)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    events.emit(db, user, "journal")
    return entry


def update_entry(db: Session, user: User, entry: JournalEntry, data: JournalUpdate) -> JournalEntry:
    values = patch_values(data, nullable=frozenset({"mood"}))
    if "tags" in values:
        entry.tags = _tags(db, user, values.pop("tags"))
    for key, value in values.items():
        setattr(entry, key, value)
    db.commit()
    db.refresh(entry)
    return entry


def delete_entry(db: Session, entry: JournalEntry) -> None:
    paths = [p.image_path for p in entry.photos]
    db.delete(entry)
    db.commit()
    for path in paths:
        files.delete(path)


async def add_photo(
    db: Session, user: User, entry: JournalEntry, upload: UploadFile
) -> JournalPhoto:
    if len(entry.photos) >= MAX_PHOTOS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=f"Не больше {MAX_PHOTOS} фото.")
    path = await files.save_image(upload, "journal")
    photo = JournalPhoto(entry_id=entry.id, image_path=path)
    db.add(photo)
    db.commit()
    db.refresh(photo)
    events.emit(db, user, "journal_photo")  # «Первое фото в дневнике» (photo frame)
    return photo


def delete_photo(db: Session, entry: JournalEntry, photo_id: int) -> None:
    photo = db.get(JournalPhoto, photo_id)
    if photo is None or photo.entry_id != entry.id:  # ownership through the parent entry
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Не найдено.")
    path = photo.image_path
    db.delete(photo)
    db.commit()
    files.delete(path)


def archive(db: Session, user: User) -> list[dict]:
    year = extract("year", JournalEntry.date)
    month = extract("month", JournalEntry.date)
    rows = db.execute(
        select(year.label("y"), month.label("m"), func.count(JournalEntry.id))
        .where(JournalEntry.user_id == user.id)
        .group_by("y", "m")
        .order_by(year.desc(), month.desc())
    ).all()
    return [{"year": int(y), "month": int(m), "count": n} for y, m, n in rows]


def on_this_day(db: Session, user: User) -> list[JournalEntry]:
    """Entries with the same day and month in earlier years (spec §3.17)."""
    today = local_today()
    query = _entries(user).where(
        extract("month", JournalEntry.date) == today.month,
        extract("day", JournalEntry.date) == today.day,
        extract("year", JournalEntry.date) < today.year,
    )
    return list(db.scalars(query.order_by(JournalEntry.date.desc())))


def related(db: Session, user: User, entry: JournalEntry) -> list[JournalEntry]:
    """Entries with a shared tag or from the same month (any year)."""
    tag_ids = [t.id for t in entry.tags]
    same_tag = select(journal_entry_tags.c.entry_id).where(journal_entry_tags.c.tag_id.in_(tag_ids))
    query = _entries(user).where(
        JournalEntry.id != entry.id,
        or_(
            JournalEntry.id.in_(same_tag),
            extract("month", JournalEntry.date) == entry.date.month,
        ),
    )
    return list(db.scalars(query.order_by(JournalEntry.date.desc()).limit(RELATED_LIMIT)))


# --- tags --------------------------------------------------------------------------------


def list_tags(db: Session, user: User) -> list[Tag]:
    return list(db.scalars(select(Tag).where(Tag.user_id == user.id).order_by(Tag.name)))


def _save_tag(db: Session, tag: Tag) -> Tag:
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise conflict("Такой тег уже есть.") from error
    db.refresh(tag)
    return tag


def _duplicate(db: Session, user: User, name: str, exclude: int | None = None) -> None:
    query = select(Tag.id).where(Tag.user_id == user.id, func.lower(Tag.name) == name.lower())
    if exclude:
        query = query.where(Tag.id != exclude)
    if db.scalar(query) is not None:
        raise conflict("Такой тег уже есть.")


def create_tag(db: Session, user: User, data: TagCreate) -> Tag:
    name = data.name.strip()
    _duplicate(db, user, name)
    tag = Tag(user_id=user.id, name=name)
    db.add(tag)
    return _save_tag(db, tag)


def update_tag(db: Session, user: User, tag: Tag, data: TagUpdate) -> Tag:
    if data.name:
        _duplicate(db, user, data.name.strip(), exclude=tag.id)
        tag.name = data.name.strip()
    return _save_tag(db, tag)
