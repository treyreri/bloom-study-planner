"""Terms (track → topic → term), language dictionaries and the shared practice mode
(spec §3.11, §3.12, §5.9).

Nested records are checked through the whole parent chain up to the user: a foreign id in the
path is 404, a foreign parent id in the body is 400 (as check_related does elsewhere).
"""

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.learning import Example, Language, Term, Topic, Track, Word
from app.models.user import User
from app.schemas.learning import (
    ExampleCreate,
    ExampleUpdate,
    LanguageCreate,
    LanguageUpdate,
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


def bad_request(message: str) -> HTTPException:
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
        raise bad_request(FOREIGN_TRACK)
    return track


def own_language(db: Session, language_id: int, user: User) -> Language:
    language = db.get(Language, language_id)
    if language is None or language.user_id != user.id:
        raise bad_request(FOREIGN_LANGUAGE)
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
        raise bad_request(FOREIGN_TOPIC)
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
    own_language(db, data.language_id, user)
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
