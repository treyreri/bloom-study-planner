"""What to bring: things of each subject and the bag of a date (spec §3.14, §5.9)."""

from datetime import date

from fastapi import APIRouter, status

from app.core.deps import CurrentUser, DbSession, get_owned_or_404
from app.models.study import Subject
from app.schemas.bag import Bag, BagChange, SubjectItemCreate, SubjectItemRead
from app.services import bag as service
from app.services import common

items = APIRouter(prefix="/subjects", tags=["study"])
router = APIRouter(prefix="/bag", tags=["study"])


@items.get("/{subject_id}/items/", response_model=list[SubjectItemRead],
           summary="Вещи, нужные предмету")  # fmt: skip
def list_items(subject_id: int, user: CurrentUser, db: DbSession):
    return service.list_items(db, get_owned_or_404(db, Subject, subject_id, user))


@items.post("/{subject_id}/items/", response_model=SubjectItemRead,
            status_code=status.HTTP_201_CREATED, summary="Добавить вещь предмету")  # fmt: skip
def add_item(subject_id: int, data: SubjectItemCreate, user: CurrentUser, db: DbSession):
    return service.add_item(db, get_owned_or_404(db, Subject, subject_id, user), data.title)


@items.patch("/{subject_id}/items/{item_id}", response_model=SubjectItemRead,
             summary="Переименовать вещь")  # fmt: skip
def rename_item(
    subject_id: int, item_id: int, data: SubjectItemCreate, user: CurrentUser, db: DbSession
):
    subject = get_owned_or_404(db, Subject, subject_id, user)
    item = service.get_item_or_404(db, subject, item_id)
    item.title = service.clean(data.title) or item.title
    db.commit()
    db.refresh(item)
    return item


@items.delete("/{subject_id}/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT,
              summary="Удалить вещь")  # fmt: skip
def delete_item(subject_id: int, item_id: int, user: CurrentUser, db: DbSession):
    subject = get_owned_or_404(db, Subject, subject_id, user)
    common.delete(db, service.get_item_or_404(db, subject, item_id))


@router.get("/{day}", response_model=Bag, summary="Что взять: вещи всех пар выбранной даты")
def read_bag(day: date, user: CurrentUser, db: DbSession):
    return service.bag(db, user, day)


@router.patch("/{day}", response_model=Bag,
              summary="Отметка «Уже в сумке» или разовая вещь этой даты")  # fmt: skip
def change_bag(day: date, data: BagChange, user: CurrentUser, db: DbSession):
    return service.change(db, user, day, data)
