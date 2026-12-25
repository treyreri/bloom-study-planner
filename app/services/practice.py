"""Card practice for terms and words (spec §3.11, §3.12): shuffled rounds, «Ещё раз», resume."""

import random

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutils import utc_now
from app.models.learning import Practice, Term, Word
from app.models.user import User
from app.schemas.learning import PracticeStart
from app.services.learning import (
    FOREIGN_TOPIC,
    bad_request,
    own_language,
    owned_topic,
)


def _card_ids(db: Session, data: PracticeStart) -> list[int]:
    if data.topic_id is not None:
        query = select(Term.id).where(Term.topic_id == data.topic_id)
    else:
        query = select(Word.id).where(Word.language_id == data.language_id)
    return list(db.scalars(query))


def _existing(db: Session, practice: Practice, ids: list[int]) -> set[int]:
    if not ids:
        return set()
    model = Term if practice.topic_id is not None else Word
    parent = Term.topic_id if model is Term else Word.language_id
    target = practice.topic_id if model is Term else practice.language_id
    return set(db.scalars(select(model.id).where(model.id.in_(ids), parent == target)))


def start_practice(db: Session, user: User, data: PracticeStart) -> tuple[Practice, bool]:
    """
    «Повторить»: continue the unfinished session for the same topic or language and direction,
    or start a new one («Начать заново» passes restart). Only that topic's cards are taken.
    Returns the session and whether it was resumed.
    """
    if data.topic_id is not None:
        if owned_topic(db, data.topic_id, user) is None:
            raise bad_request(FOREIGN_TOPIC)
        direction = "term"
    else:
        own_language(db, data.language_id, user)
        direction = data.direction or "word_translation"
        if direction == "term":
            direction = "word_translation"
    target = (
        Practice.topic_id == data.topic_id
        if data.topic_id is not None
        else Practice.language_id == data.language_id
    )
    current = db.scalar(
        select(Practice)
        .where(Practice.user_id == user.id, target, Practice.direction == direction,
               Practice.finished_at.is_(None))
        .order_by(Practice.id.desc())
    )  # fmt: skip
    if current is not None and not data.restart:
        return current, True
    if current is not None:
        db.delete(current)
    ids = _card_ids(db, data)
    random.shuffle(ids)
    practice = Practice(
        user_id=user.id, topic_id=data.topic_id, language_id=data.language_id,
        direction=direction, ordered_ids=ids, cursor=0, retry_ids=[],
        finished_at=None if ids else utc_now(),
    )  # fmt: skip
    db.add(practice)
    db.commit()
    db.refresh(practice)
    return practice, False


def _skip_deleted(db: Session, practice: Practice) -> set[int]:
    """Move the cursor past deleted cards; start the retry round or finish at the end."""
    while practice.finished_at is None:
        existing = _existing(db, practice, practice.ordered_ids)
        while practice.cursor < len(practice.ordered_ids) and (
            practice.ordered_ids[practice.cursor] not in existing
        ):
            practice.cursor += 1
        if practice.cursor < len(practice.ordered_ids):
            return existing
        retry = [i for i in practice.retry_ids if i in _existing(db, practice, practice.retry_ids)]
        if retry:
            practice.ordered_ids, practice.retry_ids = retry, []
            practice.cursor, practice.is_retry_round = 0, True
        else:
            practice.finished_at = utc_now()
    return set()


def _card(db: Session, practice: Practice, card_id: int) -> dict:
    if practice.topic_id is not None:
        term = db.get(Term, card_id)
        return {"id": term.id, "front": term.title, "back": term.definition, "usage": term.usage,
                "code": term.code, "contrast": term.contrast, "url": term.url}  # fmt: skip
    word = db.get(Word, card_id)
    forward = practice.direction == "word_translation"
    return {
        "id": word.id,
        "front": word.expression if forward else word.translation,
        "back": word.translation if forward else word.expression,
        "pronunciation": word.pronunciation, "notes": word.notes,
        "examples": [{"sentence": e.sentence, "translation": e.translation}
                     for e in word.examples],
    }  # fmt: skip


def practice_read(db: Session, practice: Practice, resumed: bool = False) -> dict:
    existing = _skip_deleted(db, practice)
    db.commit()
    finished = practice.finished_at is not None
    alive = [i for i in practice.ordered_ids if i in existing]
    before = [i for i in practice.ordered_ids[: practice.cursor] if i in existing]
    return {
        "id": practice.id, "topic_id": practice.topic_id, "language_id": practice.language_id,
        "direction": practice.direction, "position": 0 if finished else len(before) + 1,
        "total": len(alive), "retry_round": practice.is_retry_round,
        "retry_count": len(practice.retry_ids), "finished": finished, "resumed": resumed,
        "card": None if finished else _card(db, practice, practice.ordered_ids[practice.cursor]),
    }  # fmt: skip


def answer(db: Session, practice: Practice, card_id: int, result: str) -> dict:
    """«Помню» / «Ещё раз» for the current card; an answer for another card changes nothing."""
    _skip_deleted(db, practice)
    if practice.finished_at is None and practice.ordered_ids[practice.cursor] == card_id:
        if result == "retry" and card_id not in practice.retry_ids:
            practice.retry_ids = [*practice.retry_ids, card_id]
        practice.cursor += 1
    return practice_read(db, practice)
