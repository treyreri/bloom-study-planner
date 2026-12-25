"""Future Me letters (spec §3.18, §5.9).

The text of a sealed letter never leaves the server before unlock_at: the list returns only
envelopes, GET returns the text only for a draft or an opened letter, and every error message
is fixed text. unlock_at is midnight of open_date in the letter's own zone, fixed in UTC at
sealing, so a new profile zone, country or device clock does not move it. This is an access
rule of the app, not protection from the owner of the database.
"""

from datetime import datetime, time
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.timeutils import utc_now
from app.models.user import User
from app.models.writing import Letter
from app.schemas.writing import LetterCreate, LetterUpdate
from app.services.common import conflict, patch_values

NOT_FOUND = "Не найдено."
SEALED = "Письмо запечатано: его нельзя изменить, перенести или удалить."
NOT_YET = "Письмо ещё нельзя открыть."
NOT_SEALED = "Сначала запечатайте письмо."
ALREADY_SEALED = "Письмо уже запечатано."
EMPTY = "Напишите текст письма перед тем, как запечатать."
PAST_DATE = "Дата открытия должна быть позже сегодняшнего дня."


def unlock_moment(open_date, timezone: str) -> datetime:
    """Midnight of open_date in the zone, in UTC."""
    local = datetime.combine(open_date, time(0), tzinfo=ZoneInfo(timezone))
    return local.astimezone(ZoneInfo("UTC"))


def letter_status(letter: Letter, now: datetime | None = None) -> str:
    if letter.sealed_at is None:
        return "draft"
    if letter.opened_at is not None:
        return "opened"
    return "ready" if (now or utc_now()) >= letter.unlock_at else "sealed"


def meta(letter: Letter, now: datetime | None = None) -> dict:
    return {
        "id": letter.id, "envelope_title": letter.envelope_title, "open_date": letter.open_date,
        "timezone": letter.timezone, "unlock_at": letter.unlock_at,
        "sealed_at": letter.sealed_at, "opened_at": letter.opened_at,
        "created_at": letter.created_at, "status": letter_status(letter, now),
    }  # fmt: skip


def read(letter: Letter) -> dict:
    """The text only for a draft or an already opened letter."""
    data = meta(letter)
    data["body"] = letter.body if data["status"] in ("draft", "opened") else None
    return data


def get_or_404(db: Session, letter_id: int, user: User, lock: bool = False) -> Letter:
    """Someone else's letter is always 404."""
    query = select(Letter).where(Letter.id == letter_id, Letter.user_id == user.id)
    letter = db.scalar(query.with_for_update() if lock else query)
    if letter is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return letter


def list_letters(db: Session, user: User) -> list[dict]:
    letters = db.scalars(
        select(Letter).where(Letter.user_id == user.id).order_by(Letter.open_date, Letter.id)
    ).all()
    now = utc_now()
    return [meta(letter, now) for letter in letters]


def _check_date(open_date, timezone: str) -> None:
    today_there = utc_now().astimezone(ZoneInfo(timezone)).date()
    if open_date <= today_there:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=PAST_DATE)


def create(db: Session, user: User, data: LetterCreate) -> Letter:
    values = data.model_dump()
    values["timezone"] = values["timezone"] or settings.TIME_ZONE
    values["envelope_title"] = values["envelope_title"].strip()
    _check_date(values["open_date"], values["timezone"])
    letter = Letter(user_id=user.id, created_at=utc_now(), **values)
    db.add(letter)
    db.commit()
    db.refresh(letter)
    return letter


def _draft_only(letter: Letter) -> None:
    if letter.sealed_at is not None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=SEALED)


def update(db: Session, user: User, letter_id: int, data: LetterUpdate) -> Letter:
    letter = get_or_404(db, letter_id, user, lock=True)
    _draft_only(letter)
    values = patch_values(data)
    if "envelope_title" in values:
        values["envelope_title"] = values["envelope_title"].strip()
    for key, value in values.items():
        setattr(letter, key, value)
    if {"open_date", "timezone"} & values.keys():
        _check_date(letter.open_date, letter.timezone)
    db.commit()
    db.refresh(letter)
    return letter


def delete(db: Session, user: User, letter_id: int) -> None:
    letter = get_or_404(db, letter_id, user, lock=True)
    _draft_only(letter)
    db.delete(letter)
    db.commit()


def seal(db: Session, user: User, letter_id: int) -> Letter:
    """Fixes unlock_at in UTC and locks the letter, in one transaction (row lock)."""
    letter = get_or_404(db, letter_id, user, lock=True)
    if letter.sealed_at is not None:
        raise conflict(ALREADY_SEALED)
    if not letter.body.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=EMPTY)
    _check_date(letter.open_date, letter.timezone)
    letter.unlock_at = unlock_moment(letter.open_date, letter.timezone)
    letter.sealed_at = utc_now()
    db.commit()
    db.refresh(letter)
    return letter


def open_letter(db: Session, user: User, letter_id: int) -> Letter:
    """403 before unlock_at (server time); the first opening is recorded once."""
    letter = get_or_404(db, letter_id, user, lock=True)
    if letter.sealed_at is None:
        raise conflict(NOT_SEALED)
    now = utc_now()
    if now < letter.unlock_at:
        db.rollback()
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=NOT_YET)
    if letter.opened_at is None:
        letter.opened_at = now
    db.commit()
    db.refresh(letter)
    return letter
