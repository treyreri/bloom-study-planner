"""Memory Garden: journal entries, photos, tags, archive, «В этот день»."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile, status

from app.core.deps import CurrentUser, DbSession, get_owned_or_404
from app.models.journal import JournalEntry, Tag
from app.schemas.journal import (
    ArchiveMonth,
    JournalCreate,
    JournalFilters,
    JournalRead,
    JournalUpdate,
    PhotoRead,
    TagCreate,
    TagRead,
    TagUpdate,
)
from app.services import common, journal

router = APIRouter(prefix="/journal", tags=["journal"])
tags = APIRouter(prefix="/tags", tags=["journal"])


@router.get(
    "/", response_model=list[JournalRead], summary="Записи (поиск, тег, год, месяц, настроение)"
)
def list_entries(user: CurrentUser, db: DbSession, filters: Annotated[JournalFilters, Depends()]):
    return journal.list_entries(db, user, filters)


@router.post("/", response_model=JournalRead, status_code=status.HTTP_201_CREATED,
             summary="Новая запись")  # fmt: skip
def create_entry(data: JournalCreate, user: CurrentUser, db: DbSession):
    return journal.create_entry(db, user, data)


@router.get(
    "/archive", response_model=list[ArchiveMonth], summary="Число записей по годам и месяцам"
)
def archive(user: CurrentUser, db: DbSession):
    return journal.archive(db, user)


@router.get("/on-this-day", response_model=list[JournalRead],
            summary="Записи этого дня в прошлые годы")  # fmt: skip
def on_this_day(user: CurrentUser, db: DbSession):
    return journal.on_this_day(db, user)


@router.get("/{entry_id}", response_model=JournalRead, summary="Одна запись")
def read_entry(entry_id: int, user: CurrentUser, db: DbSession):
    return get_owned_or_404(db, JournalEntry, entry_id, user)


@router.patch("/{entry_id}", response_model=JournalRead, summary="Изменить запись")
def update_entry(entry_id: int, data: JournalUpdate, user: CurrentUser, db: DbSession):
    entry = get_owned_or_404(db, JournalEntry, entry_id, user)
    return journal.update_entry(db, user, entry, data)


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить запись")
def delete_entry(entry_id: int, user: CurrentUser, db: DbSession):
    journal.delete_entry(db, get_owned_or_404(db, JournalEntry, entry_id, user))


@router.get("/{entry_id}/related", response_model=list[JournalRead],
            summary="Связанные воспоминания (тот же тег или месяц)")  # fmt: skip
def related(entry_id: int, user: CurrentUser, db: DbSession):
    return journal.related(db, user, get_owned_or_404(db, JournalEntry, entry_id, user))


@router.post("/{entry_id}/photos", response_model=PhotoRead, status_code=status.HTTP_201_CREATED,
             summary="Добавить фото (JPEG, PNG или WebP, до 5 МБ)")  # fmt: skip
async def add_photo(
    entry_id: int, user: CurrentUser, db: DbSession, photo: Annotated[UploadFile, File()]
):
    entry = get_owned_or_404(db, JournalEntry, entry_id, user)
    return await journal.add_photo(db, user, entry, photo)


@router.delete("/{entry_id}/photos/{photo_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Удалить фото")  # fmt: skip
def delete_photo(entry_id: int, photo_id: int, user: CurrentUser, db: DbSession):
    journal.delete_photo(db, get_owned_or_404(db, JournalEntry, entry_id, user), photo_id)


# --- tags --------------------------------------------------------------------------------


@tags.get("/", response_model=list[TagRead], summary="Теги")
def list_tags(user: CurrentUser, db: DbSession):
    return journal.list_tags(db, user)


@tags.post("/", response_model=TagRead, status_code=status.HTTP_201_CREATED, summary="Новый тег")
def create_tag(data: TagCreate, user: CurrentUser, db: DbSession):
    return journal.create_tag(db, user, data)


@tags.get("/{tag_id}", response_model=TagRead, summary="Один тег")
def read_tag(tag_id: int, user: CurrentUser, db: DbSession):
    return get_owned_or_404(db, Tag, tag_id, user)


@tags.patch("/{tag_id}", response_model=TagRead, summary="Переименовать тег")
def update_tag(tag_id: int, data: TagUpdate, user: CurrentUser, db: DbSession):
    return journal.update_tag(db, user, get_owned_or_404(db, Tag, tag_id, user), data)


@tags.delete("/{tag_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить тег")
def delete_tag(tag_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, get_owned_or_404(db, Tag, tag_id, user))
