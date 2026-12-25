"""Brain Dump: quick notes and conversion."""

from fastapi import APIRouter, status

from app.core.deps import CurrentUser, DbSession, get_owned_or_404
from app.models.braindump import BrainDumpItem
from app.schemas.braindump import (
    BrainDumpConvert,
    BrainDumpConverted,
    BrainDumpCreate,
    BrainDumpRead,
    BrainDumpUpdate,
)
from app.services import braindump, common

router = APIRouter(prefix="/braindump", tags=["braindump"])


@router.get("/", response_model=list[BrainDumpRead], summary="Записи (необработанные сверху)")
def list_items(user: CurrentUser, db: DbSession):
    return braindump.list_items(db, user)


@router.post("/", response_model=BrainDumpRead, status_code=status.HTTP_201_CREATED,
             summary="Быстрая заметка")  # fmt: skip
def create_item(data: BrainDumpCreate, user: CurrentUser, db: DbSession):
    return braindump.create_item(db, user, data)


@router.get("/{item_id}", response_model=BrainDumpRead, summary="Одна запись")
def read_item(item_id: int, user: CurrentUser, db: DbSession):
    return get_owned_or_404(db, BrainDumpItem, item_id, user)


@router.patch("/{item_id}", response_model=BrainDumpRead, summary="Изменить текст")
def update_item(item_id: int, data: BrainDumpUpdate, user: CurrentUser, db: DbSession):
    return braindump.update_item(db, get_owned_or_404(db, BrainDumpItem, item_id, user), data)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить запись")
def delete_item(item_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, get_owned_or_404(db, BrainDumpItem, item_id, user))


@router.post("/{item_id}/convert", response_model=BrainDumpConverted,
             summary="Преобразовать в задачу, цель, идею или запись дневника")  # fmt: skip
def convert(item_id: int, data: BrainDumpConvert, user: CurrentUser, db: DbSession):
    item = get_owned_or_404(db, BrainDumpItem, item_id, user)
    return braindump.convert(db, user, item, data)
