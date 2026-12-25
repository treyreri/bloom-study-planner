"""University applications: deadlines with time zones, own checklists, submission (spec §3.10).

Ticks only mean «document ready»; only `submitted` (the «Заявка подана» button) records the
submission, and it can be undone. A passed deadline changes nothing in the data.
"""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.timeutils import utc_now
from app.models.admissions import Application, DocumentItem
from app.models.user import User
from app.schemas.admissions import (
    ApplicationCreate,
    ApplicationUpdate,
    DocumentCreate,
    DocumentUpdate,
)
from app.services.common import patch_values

NOT_FOUND = "Не найдено."


def deadline_at(app: Application) -> datetime | None:
    """The exact deadline in UTC; None when the university gave only a date."""
    if app.deadline_time is None:
        return None
    local = datetime.combine(app.deadline_date, app.deadline_time, tzinfo=ZoneInfo(app.timezone))
    return local.astimezone(ZoneInfo("UTC"))


def _sort_key(app: Application) -> datetime:
    """Exact deadline, or the end of the deadline day in the university's zone (only for order)."""
    exact = deadline_at(app)
    if exact is not None:
        return exact
    end = datetime.combine(app.deadline_date + timedelta(days=1), time(0), ZoneInfo(app.timezone))
    return end.astimezone(ZoneInfo("UTC"))


def application_read(app: Application, now: datetime | None = None) -> dict:
    now = now or utc_now()
    return {
        "id": app.id, "university": app.university, "program": app.program, "round": app.round,
        "deadline_date": app.deadline_date, "deadline_time": app.deadline_time,
        "timezone": app.timezone, "deadline_at": deadline_at(app), "portal_url": app.portal_url,
        "notes": app.notes, "submitted_at": app.submitted_at,
        "is_overdue": app.submitted_at is None and _sort_key(app) <= now,
        "ready_count": sum(d.ready for d in app.documents), "total": len(app.documents),
    }  # fmt: skip


def list_applications(db: Session, user: User, submitted: bool | None = None) -> list[dict]:
    """Nearest not-submitted applications first; submitted ones are a separate filter."""
    query = select(Application).where(Application.user_id == user.id)
    if submitted is True:
        query = query.where(Application.submitted_at.is_not(None))
    elif submitted is False:
        query = query.where(Application.submitted_at.is_(None))
    apps = sorted(db.scalars(query).all(), key=lambda a: (a.submitted_at is not None, _sort_key(a)))
    now = utc_now()
    return [application_read(a, now) for a in apps]


def create_application(db: Session, user: User, data: ApplicationCreate) -> Application:
    values = data.model_dump()
    values["timezone"] = values["timezone"] or settings.TIME_ZONE
    app = Application(user_id=user.id, **values)
    db.add(app)
    db.commit()
    db.refresh(app)
    return app


def update_application(db: Session, app: Application, data: ApplicationUpdate) -> Application:
    values = patch_values(data, nullable=frozenset({"deadline_time"}))
    submitted = values.pop("submitted", None)
    for key, value in values.items():
        setattr(app, key, value)
    if submitted is True and app.submitted_at is None:
        app.submitted_at = utc_now()
    elif submitted is False:
        app.submitted_at = None
    db.commit()
    db.refresh(app)
    return app


# --- documents (ownership through the application) -------------------------------------


def _renumber(app: Application, docs: list[DocumentItem]) -> None:
    for position, doc in enumerate(docs):
        doc.position = position


def get_document_or_404(app: Application, document_id: int) -> DocumentItem:
    doc = next((d for d in app.documents if d.id == document_id), None)
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return doc


def add_document(db: Session, app: Application, data: DocumentCreate) -> DocumentItem:
    doc = DocumentItem(application_id=app.id, title=data.title.strip(), position=len(app.documents))
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def update_document(
    db: Session, app: Application, doc: DocumentItem, data: DocumentUpdate
) -> DocumentItem:
    values = patch_values(data)
    if "title" in values:
        doc.title = values["title"].strip()
    if "ready" in values:
        doc.ready = values["ready"]
    if "position" in values:
        docs = [d for d in app.documents if d.id != doc.id]
        docs.insert(min(values["position"], len(docs)), doc)
        _renumber(app, docs)
    db.commit()
    db.refresh(doc)
    return doc


def delete_document(db: Session, app: Application, doc: DocumentItem) -> None:
    db.delete(doc)
    db.flush()
    db.refresh(app)
    _renumber(app, list(app.documents))
    db.commit()


def copy_documents(db: Session, target: Application, source: Application) -> list[DocumentItem]:
    """Only titles and order are copied (marks start empty); appended after the current list."""
    start = len(target.documents)
    for offset, doc in enumerate(source.documents):
        db.add(DocumentItem(application_id=target.id, title=doc.title, position=start + offset))
    db.commit()
    db.refresh(target)
    return list(target.documents)
