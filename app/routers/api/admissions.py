"""Universities: applications and their document checklists (spec §3.10, §5.9)."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.deps import CurrentUser, DbSession, get_owned_or_404
from app.models.admissions import Application
from app.schemas.admissions import (
    ApplicationCreate,
    ApplicationRead,
    ApplicationUpdate,
    DocumentCopy,
    DocumentCreate,
    DocumentRead,
    DocumentUpdate,
)
from app.services import admissions, common

router = APIRouter(prefix="/applications", tags=["universities"])
CREATED = status.HTTP_201_CREATED
NO_CONTENT = status.HTTP_204_NO_CONTENT


@router.get("/", response_model=list[ApplicationRead],
            summary="Заявки: сначала ближайшие неподанные")  # fmt: skip
def list_applications(
    user: CurrentUser,
    db: DbSession,
    submitted: Annotated[bool | None, Query(description="true — только поданные")] = None,
):
    return admissions.list_applications(db, user, submitted)


@router.post("/", response_model=ApplicationRead, status_code=CREATED, summary="Новая заявка")
def create_application(data: ApplicationCreate, user: CurrentUser, db: DbSession):
    return admissions.application_read(admissions.create_application(db, user, data))


@router.get("/{application_id}", response_model=ApplicationRead, summary="Одна заявка")
def read_application(application_id: int, user: CurrentUser, db: DbSession):
    return admissions.application_read(get_owned_or_404(db, Application, application_id, user))


@router.patch("/{application_id}", response_model=ApplicationRead,
              summary="Изменить заявку; submitted — «Заявка подана» или отмена")  # fmt: skip
def update_application(
    application_id: int, data: ApplicationUpdate, user: CurrentUser, db: DbSession
):
    app = get_owned_or_404(db, Application, application_id, user)
    return admissions.application_read(admissions.update_application(db, app, data))


@router.delete("/{application_id}", status_code=NO_CONTENT, summary="Удалить заявку")
def delete_application(application_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, get_owned_or_404(db, Application, application_id, user))


# --- documents --------------------------------------------------------------------------


@router.get("/{application_id}/documents/", response_model=list[DocumentRead],
            summary="Чек-лист документов заявки")  # fmt: skip
def list_documents(application_id: int, user: CurrentUser, db: DbSession):
    return get_owned_or_404(db, Application, application_id, user).documents


@router.post("/{application_id}/documents/", response_model=DocumentRead, status_code=CREATED,
             summary="Добавить документ")  # fmt: skip
def add_document(application_id: int, data: DocumentCreate, user: CurrentUser, db: DbSession):
    app = get_owned_or_404(db, Application, application_id, user)
    return admissions.add_document(db, app, data)


@router.post("/{application_id}/documents/copy", response_model=list[DocumentRead],
             status_code=CREATED,
             summary="Скопировать названия и порядок документов из другой заявки")  # fmt: skip
def copy_documents(application_id: int, data: DocumentCopy, user: CurrentUser, db: DbSession):
    target = get_owned_or_404(db, Application, application_id, user)
    source = get_owned_or_404(db, Application, data.from_application_id, user)
    return admissions.copy_documents(db, target, source)


@router.patch("/{application_id}/documents/{document_id}", response_model=DocumentRead,
              summary="Переименовать, отметить готовность или переместить документ")  # fmt: skip
def update_document(
    application_id: int, document_id: int, data: DocumentUpdate, user: CurrentUser, db: DbSession
):
    app = get_owned_or_404(db, Application, application_id, user)
    doc = admissions.get_document_or_404(app, document_id)
    return admissions.update_document(db, app, doc, data)


@router.delete("/{application_id}/documents/{document_id}", status_code=NO_CONTENT,
               summary="Удалить документ")  # fmt: skip
def delete_document(application_id: int, document_id: int, user: CurrentUser, db: DbSession):
    app = get_owned_or_404(db, Application, application_id, user)
    admissions.delete_document(db, app, admissions.get_document_or_404(app, document_id))
