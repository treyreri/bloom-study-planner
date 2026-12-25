"""Terms, language dictionaries and practice (spec §3.11, §3.12, §5.9)."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.deps import CurrentUser, DbSession, get_owned_or_404
from app.models.learning import Language, Practice, Track
from app.schemas.learning import (
    ExampleCreate,
    ExampleRead,
    ExampleUpdate,
    LanguageCreate,
    LanguageRead,
    LanguageUpdate,
    PracticeAnswer,
    PracticeRead,
    PracticeStart,
    TermCreate,
    TermRead,
    TermUpdate,
    TopicCreate,
    TopicRead,
    TopicUpdate,
    TrackCreate,
    TrackRead,
    TrackUpdate,
    WordCreate,
    WordRead,
    WordUpdate,
)
from app.services import common, learning
from app.services import practice as practice_service

CREATED = status.HTTP_201_CREATED
NO_CONTENT = status.HTTP_204_NO_CONTENT
Search = Annotated[str | None, Query(max_length=200, description="Поиск по тексту")]

tracks = APIRouter(prefix="/tracks", tags=["terms"])
topics = APIRouter(prefix="/topics", tags=["terms"])
terms = APIRouter(prefix="/terms", tags=["terms"])
languages = APIRouter(prefix="/languages", tags=["languages"])
words = APIRouter(prefix="/words", tags=["languages"])
practice = APIRouter(prefix="/practice", tags=["practice"])


# --- tracks -----------------------------------------------------------------------------


@tracks.get("/", response_model=list[TrackRead], summary="Направления")
def list_tracks(user: CurrentUser, db: DbSession):
    return learning.list_tracks(db, user)


@tracks.post("/", response_model=TrackRead, status_code=CREATED, summary="Новое направление")
def create_track(data: TrackCreate, user: CurrentUser, db: DbSession):
    return learning.track_read(db, learning.create_track(db, user, data.title))


@tracks.get("/{track_id}", response_model=TrackRead, summary="Одно направление")
def read_track(track_id: int, user: CurrentUser, db: DbSession):
    return learning.track_read(db, get_owned_or_404(db, Track, track_id, user))


@tracks.patch("/{track_id}", response_model=TrackRead, summary="Переименовать направление")
def rename_track(track_id: int, data: TrackUpdate, user: CurrentUser, db: DbSession):
    track = get_owned_or_404(db, Track, track_id, user)
    return learning.track_read(db, learning.rename_track(db, track, data.title))


@tracks.delete("/{track_id}", status_code=NO_CONTENT,
               summary="Удалить направление вместе с темами и карточками")  # fmt: skip
def delete_track(track_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, get_owned_or_404(db, Track, track_id, user))


# --- topics -----------------------------------------------------------------------------


@topics.get("/", response_model=list[TopicRead], summary="Темы")
def list_topics(user: CurrentUser, db: DbSession, track_id: int | None = None):
    return learning.list_topics(db, user, track_id)


@topics.post("/", response_model=TopicRead, status_code=CREATED, summary="Новая тема")
def create_topic(data: TopicCreate, user: CurrentUser, db: DbSession):
    return learning.topic_read(learning.create_topic(db, user, data))


@topics.get("/{topic_id}", response_model=TopicRead, summary="Одна тема")
def read_topic(topic_id: int, user: CurrentUser, db: DbSession):
    return learning.topic_read(learning.topic_or_404(db, topic_id, user))


@topics.patch("/{topic_id}", response_model=TopicRead,
              summary="Переименовать тему или перенести в другое направление")  # fmt: skip
def update_topic(topic_id: int, data: TopicUpdate, user: CurrentUser, db: DbSession):
    topic = learning.topic_or_404(db, topic_id, user)
    return learning.topic_read(learning.update_topic(db, user, topic, data))


@topics.delete("/{topic_id}", status_code=NO_CONTENT, summary="Удалить тему с карточками")
def delete_topic(topic_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, learning.topic_or_404(db, topic_id, user))


# --- terms ------------------------------------------------------------------------------


@terms.get("/", response_model=list[TermRead],
           summary="Карточки; поиск по названию и тексту")  # fmt: skip
def list_terms(
    user: CurrentUser,
    db: DbSession,
    track_id: int | None = None,
    topic_id: int | None = None,
    q: Search = None,
):
    return learning.list_terms(db, user, track_id, topic_id, q)


@terms.post("/", response_model=TermRead, status_code=CREATED, summary="Новая карточка")
def create_term(data: TermCreate, user: CurrentUser, db: DbSession):
    return learning.create_term(db, user, data)


@terms.get("/{term_id}", response_model=TermRead, summary="Одна карточка")
def read_term(term_id: int, user: CurrentUser, db: DbSession):
    return learning.term_or_404(db, term_id, user)


@terms.patch("/{term_id}", response_model=TermRead, summary="Изменить карточку")
def update_term(term_id: int, data: TermUpdate, user: CurrentUser, db: DbSession):
    return learning.update_term(db, learning.term_or_404(db, term_id, user), data)


@terms.delete("/{term_id}", status_code=NO_CONTENT, summary="Удалить карточку")
def delete_term(term_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, learning.term_or_404(db, term_id, user))


# --- languages --------------------------------------------------------------------------


@languages.get("/", response_model=list[LanguageRead], summary="Словари")
def list_languages(user: CurrentUser, db: DbSession):
    return learning.list_languages(db, user)


@languages.post("/", response_model=LanguageRead, status_code=CREATED, summary="Новый словарь")
def create_language(data: LanguageCreate, user: CurrentUser, db: DbSession):
    return learning.language_read(db, learning.create_language(db, user, data))


@languages.get("/{language_id}", response_model=LanguageRead, summary="Один словарь")
def read_language(language_id: int, user: CurrentUser, db: DbSession):
    return learning.language_read(db, get_owned_or_404(db, Language, language_id, user))


@languages.patch("/{language_id}", response_model=LanguageRead, summary="Изменить словарь")
def update_language(language_id: int, data: LanguageUpdate, user: CurrentUser, db: DbSession):
    language = get_owned_or_404(db, Language, language_id, user)
    return learning.language_read(db, learning.update_language(db, language, data))


@languages.delete("/{language_id}", status_code=NO_CONTENT, summary="Удалить словарь со словами")
def delete_language(language_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, get_owned_or_404(db, Language, language_id, user))


# --- words and examples -----------------------------------------------------------------


@words.get("/", response_model=list[WordRead],
           summary="Слова; поиск по выражению и переводу")  # fmt: skip
def list_words(user: CurrentUser, db: DbSession, language_id: int | None = None, q: Search = None):
    return learning.list_words(db, user, language_id, q)


@words.post("/", response_model=WordRead, status_code=CREATED,
            summary="Добавить слово (с примерами)")  # fmt: skip
def create_word(data: WordCreate, user: CurrentUser, db: DbSession):
    return learning.create_word(db, user, data)


@words.get("/{word_id}", response_model=WordRead, summary="Одно слово")
def read_word(word_id: int, user: CurrentUser, db: DbSession):
    return learning.word_or_404(db, word_id, user)


@words.patch("/{word_id}", response_model=WordRead, summary="Изменить слово")
def update_word(word_id: int, data: WordUpdate, user: CurrentUser, db: DbSession):
    return learning.update_word(db, learning.word_or_404(db, word_id, user), data)


@words.delete("/{word_id}", status_code=NO_CONTENT, summary="Удалить слово")
def delete_word(word_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, learning.word_or_404(db, word_id, user))


@words.get("/{word_id}/examples/", response_model=list[ExampleRead], summary="Примеры слова")
def list_examples(word_id: int, user: CurrentUser, db: DbSession):
    return learning.word_or_404(db, word_id, user).examples


@words.post("/{word_id}/examples/", response_model=ExampleRead, status_code=CREATED,
            summary="Добавить пример со своим переводом")  # fmt: skip
def add_example(word_id: int, data: ExampleCreate, user: CurrentUser, db: DbSession):
    return learning.add_example(db, learning.word_or_404(db, word_id, user), data)


@words.patch("/{word_id}/examples/{example_id}", response_model=ExampleRead,
             summary="Изменить или переместить пример")  # fmt: skip
def update_example(
    word_id: int, example_id: int, data: ExampleUpdate, user: CurrentUser, db: DbSession
):
    word = learning.word_or_404(db, word_id, user)
    return learning.update_example(db, word, learning.example_or_404(word, example_id), data)


@words.delete("/{word_id}/examples/{example_id}", status_code=NO_CONTENT,
              summary="Удалить пример")  # fmt: skip
def delete_example(word_id: int, example_id: int, user: CurrentUser, db: DbSession):
    word = learning.word_or_404(db, word_id, user)
    learning.delete_example(db, word, learning.example_or_404(word, example_id))


# --- practice ---------------------------------------------------------------------------


@practice.post("/", response_model=PracticeRead,
               summary="«Повторить»: продолжить незаконченную сессию или начать новую")  # fmt: skip
def start_practice(data: PracticeStart, user: CurrentUser, db: DbSession):
    session, resumed = practice_service.start_practice(db, user, data)
    return practice_service.practice_read(db, session, resumed)


@practice.get("/{practice_id}", response_model=PracticeRead, summary="Текущая карточка сессии")
def read_practice(practice_id: int, user: CurrentUser, db: DbSession):
    return practice_service.practice_read(db, get_owned_or_404(db, Practice, practice_id, user))


@practice.post("/{practice_id}/answer", response_model=PracticeRead,
               summary="«Помню» или «Ещё раз» для текущей карточки")  # fmt: skip
def answer(practice_id: int, data: PracticeAnswer, user: CurrentUser, db: DbSession):
    session = get_owned_or_404(db, Practice, practice_id, user)
    return practice_service.answer(db, session, data.card_id, data.result)
