"""Terms (track → topic → term), language dictionaries and the shared practice mode
(spec §3.11, §3.12, §5.9).

Nested records are checked through the whole parent chain up to the user: a foreign id in the
path is 404, a foreign parent id in the body is 400 (as check_related does elsewhere).
"""

import random

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.timeutils import utc_now
from app.models.learning import Example, Language, Practice, Term, Topic, Track, Word
from app.models.user import User
from app.schemas.learning import (
    ExampleCreate,
    ExampleUpdate,
    LanguageCreate,
    LanguageUpdate,
    PracticeStart,
    TermCreate,
    TermUpdate,
    TopicCreate,
    TopicUpdate,
    WordCreate,
    WordUpdate,
)
from app.services.common import patch_values

NOT_FOUND = "Не найдено."
FOREIGN_TRACK = "Направление не найдено."
FOREIGN_TOPIC = "Тема не найдена."
FOREIGN_LANGUAGE = "Словарь не найден."


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)


def _bad(message: str) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, detail=message)


def _like(q: str) -> str:
    escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


# --- ownership through the parent chain -------------------------------------------------


def owned_topic(db: Session, topic_id: int, user: User) -> Topic | None:
    return db.scalar(
        select(Topic).join(Track).where(Topic.id == topic_id, Track.user_id == user.id)
    )


def owned_term(db: Session, term_id: int, user: User) -> Term | None:
    return db.scalar(
        select(Term).join(Topic).join(Track).where(Term.id == term_id, Track.user_id == user.id)
    )


def owned_word(db: Session, word_id: int, user: User) -> Word | None:
    return db.scalar(
        select(Word).join(Language).where(Word.id == word_id, Language.user_id == user.id)
    )


def topic_or_404(db: Session, topic_id: int, user: User) -> Topic:
    topic = owned_topic(db, topic_id, user)
    if topic is None:
        raise _not_found()
    return topic


def term_or_404(db: Session, term_id: int, user: User) -> Term:
    term = owned_term(db, term_id, user)
    if term is None:
        raise _not_found()
    return term


def word_or_404(db: Session, word_id: int, user: User) -> Word:
    word = owned_word(db, word_id, user)
    if word is None:
        raise _not_found()
    return word


def _own_track(db: Session, track_id: int, user: User) -> Track:
    track = db.get(Track, track_id)
    if track is None or track.user_id != user.id:
        raise _bad(FOREIGN_TRACK)
    return track


def _own_language(db: Session, language_id: int, user: User) -> Language:
    language = db.get(Language, language_id)
    if language is None or language.user_id != user.id:
        raise _bad(FOREIGN_LANGUAGE)
    return language


# --- tracks and topics ------------------------------------------------------------------


def track_read(db: Session, track: Track) -> dict:
    term_count = db.scalar(
        select(func.count(Term.id)).join(Topic).where(Topic.track_id == track.id)
    )
    return {"id": track.id, "title": track.title, "topic_count": len(track.topics),
            "term_count": term_count or 0}  # fmt: skip


def list_tracks(db: Session, user: User) -> list[dict]:
    tracks = db.scalars(select(Track).where(Track.user_id == user.id).order_by(Track.id)).all()
    return [track_read(db, t) for t in tracks]


def create_track(db: Session, user: User, title: str) -> Track:
    track = Track(user_id=user.id, title=title.strip())
    db.add(track)
    db.commit()
    db.refresh(track)
    return track


def rename_track(db: Session, track: Track, title: str) -> Track:
    track.title = title.strip()
    db.commit()
    db.refresh(track)
    return track


def topic_read(topic: Topic) -> dict:
    return {"id": topic.id, "track_id": topic.track_id, "title": topic.title,
            "term_count": len(topic.terms)}  # fmt: skip


def list_topics(db: Session, user: User, track_id: int | None = None) -> list[dict]:
    query = select(Topic).join(Track).where(Track.user_id == user.id)
    if track_id is not None:
        query = query.where(Topic.track_id == track_id)
    return [topic_read(t) for t in db.scalars(query.order_by(Topic.id)).all()]


def create_topic(db: Session, user: User, data: TopicCreate) -> Topic:
    _own_track(db, data.track_id, user)
    topic = Topic(track_id=data.track_id, title=data.title.strip())
    db.add(topic)
    db.commit()
    db.refresh(topic)
    return topic


def update_topic(db: Session, user: User, topic: Topic, data: TopicUpdate) -> Topic:
    values = patch_values(data)
    if "track_id" in values:
        _own_track(db, values["track_id"], user)
    for key, value in values.items():
        setattr(topic, key, value.strip() if isinstance(value, str) else value)
    db.commit()
    db.refresh(topic)
    return topic


# --- terms ------------------------------------------------------------------------------


def list_terms(
    db: Session,
    user: User,
    track_id: int | None = None,
    topic_id: int | None = None,
    q: str | None = None,
) -> list[Term]:
    """Search goes over the title and every text field of the card."""
    query = select(Term).join(Topic).join(Track).where(Track.user_id == user.id)
    if track_id is not None:
        query = query.where(Topic.track_id == track_id)
    if topic_id is not None:
        query = query.where(Term.topic_id == topic_id)
    if q and q.strip():
        pattern = _like(q)
        query = query.where(or_(*(
            col.ilike(pattern) for col in
            (Term.title, Term.definition, Term.usage, Term.code, Term.contrast)
        )))  # fmt: skip
    return list(db.scalars(query.order_by(Term.title, Term.id)).all())


def create_term(db: Session, user: User, data: TermCreate) -> Term:
    if owned_topic(db, data.topic_id, user) is None:
        raise _bad(FOREIGN_TOPIC)
    term = Term(**data.model_dump())
    db.add(term)
    db.commit()
    db.refresh(term)
    return term


def update_term(db: Session, term: Term, data: TermUpdate) -> Term:
    for key, value in patch_values(data).items():
        setattr(term, key, value)
    db.commit()
    db.refresh(term)
    return term


# --- languages, words, examples ---------------------------------------------------------


def language_read(db: Session, language: Language) -> dict:
    count = db.scalar(select(func.count(Word.id)).where(Word.language_id == language.id))
    return {"id": language.id, "name": language.name, "locale": language.locale,
            "direction": language.direction, "word_count": count or 0}  # fmt: skip


def list_languages(db: Session, user: User) -> list[dict]:
    query = select(Language).where(Language.user_id == user.id).order_by(Language.id)
    return [language_read(db, lang) for lang in db.scalars(query).all()]


def create_language(db: Session, user: User, data: LanguageCreate) -> Language:
    language = Language(user_id=user.id, **data.model_dump())
    db.add(language)
    db.commit()
    db.refresh(language)
    return language


def update_language(db: Session, language: Language, data: LanguageUpdate) -> Language:
    for key, value in patch_values(data).items():
        setattr(language, key, value)
    db.commit()
    db.refresh(language)
    return language


def list_words(
    db: Session, user: User, language_id: int | None = None, q: str | None = None
) -> list[Word]:
    """Search by the expression and the translation; text is stored and compared unchanged."""
    query = select(Word).join(Language).where(Language.user_id == user.id)
    if language_id is not None:
        query = query.where(Word.language_id == language_id)
    if q and q.strip():
        pattern = _like(q)
        query = query.where(or_(Word.expression.ilike(pattern), Word.translation.ilike(pattern)))
    return list(db.scalars(query.order_by(Word.id.desc())).all())


def create_word(db: Session, user: User, data: WordCreate) -> Word:
    """Several words with the same spelling and different meanings are allowed."""
    _own_language(db, data.language_id, user)
    values = data.model_dump(exclude={"examples"})
    word = Word(**values)
    word.examples = [
        Example(sentence=ex.sentence, translation=ex.translation, position=i)
        for i, ex in enumerate(data.examples)
    ]
    db.add(word)
    db.commit()
    db.refresh(word)
    return word


def update_word(db: Session, word: Word, data: WordUpdate) -> Word:
    for key, value in patch_values(data).items():
        setattr(word, key, value)
    db.commit()
    db.refresh(word)
    return word


def example_or_404(word: Word, example_id: int) -> Example:
    for example in word.examples:
        if example.id == example_id:
            return example
    raise _not_found()


def _renumber(word: Word, ordered: list[Example]) -> None:
    for i, example in enumerate(ordered):
        example.position = i


def add_example(db: Session, word: Word, data: ExampleCreate) -> Example:
    example = Example(word_id=word.id, position=len(word.examples), **data.model_dump())
    db.add(example)
    db.commit()
    db.refresh(example)
    return example


def update_example(db: Session, word: Word, example: Example, data: ExampleUpdate) -> Example:
    values = patch_values(data)
    position = values.pop("position", None)
    for key, value in values.items():
        setattr(example, key, value)
    if position is not None:
        ordered = [e for e in word.examples if e.id != example.id]
        ordered.insert(min(position, len(ordered)), example)
        _renumber(word, ordered)
    db.commit()
    db.refresh(example)
    return example


def delete_example(db: Session, word: Word, example: Example) -> None:
    db.delete(example)
    db.flush()
    db.refresh(word)
    _renumber(word, list(word.examples))
    db.commit()


# --- practice ---------------------------------------------------------------------------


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
            raise _bad(FOREIGN_TOPIC)
        direction = "term"
    else:
        _own_language(db, data.language_id, user)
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
