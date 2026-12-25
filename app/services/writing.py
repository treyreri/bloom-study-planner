"""Writing (spec §3.13): prompts from the shared set and own ones, drawn without repeats;
entries per language with a revision for conflicts between tabs."""

import random

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.timeutils import utc_now
from app.models.learning import Language
from app.models.user import User
from app.models.writing import Prompt, PromptSeen, WritingEntry
from app.schemas.writing import PromptCreate, PromptUpdate, WritingCreate, WritingUpdate
from app.services.common import conflict, patch_values

NOT_FOUND = "Не найдено."
FOREIGN_LANGUAGE = "Словарь не найден."
SHARED_PROMPT = "Общие вопросы менять нельзя: добавьте свой."
NO_PROMPTS = "Для этого языка и жанра пока нет вопросов. Добавьте свой или выберите «Моя тема»."
STALE = "Запись уже изменена в другой вкладке. Скопируйте свой текст и обновите запись."


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)


def locale_key(locale: str) -> str:
    """«en-US», «EN» and «en» share one set of prompts."""
    return locale.strip().lower().replace("_", "-").split("-")[0]


def language_key(language: Language) -> str:
    """Prompts are matched by the dictionary's code (en, fr, ko); without one, by its name."""
    return locale_key(language.locale or language.name)


def own_language(db: Session, language_id: int, user: User) -> Language:
    language = db.get(Language, language_id)
    if language is None or language.user_id != user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=FOREIGN_LANGUAGE)
    return language


# --- prompts ----------------------------------------------------------------------------


def prompt_read(prompt: Prompt, user: User) -> dict:
    return {"id": prompt.id, "locale": prompt.locale, "genre": prompt.genre,
            "question": prompt.question, "own": prompt.owner_id == user.id}  # fmt: skip


def _visible(user: User):
    return or_(Prompt.owner_id.is_(None), Prompt.owner_id == user.id)


def list_prompts(
    db: Session, user: User, locale: str | None = None, genre: str | None = None
) -> list[dict]:
    query = select(Prompt).where(_visible(user))
    if locale:
        query = query.where(Prompt.locale == locale_key(locale))
    if genre:
        query = query.where(Prompt.genre == genre)
    prompts = db.scalars(query.order_by(Prompt.owner_id.is_(None), Prompt.id)).all()
    return [prompt_read(p, user) for p in prompts]


def get_prompt_or_404(db: Session, prompt_id: int, user: User) -> Prompt:
    prompt = db.get(Prompt, prompt_id)
    if prompt is None or prompt.owner_id not in (None, user.id):
        raise _not_found()
    return prompt


def _editable(prompt: Prompt) -> Prompt:
    if prompt.owner_id is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=SHARED_PROMPT)
    return prompt


def create_prompt(db: Session, user: User, data: PromptCreate) -> Prompt:
    prompt = Prompt(owner_id=user.id, locale=locale_key(data.locale), genre=data.genre,
                    question=data.question.strip())  # fmt: skip
    db.add(prompt)
    db.commit()
    db.refresh(prompt)
    return prompt


def update_prompt(db: Session, prompt: Prompt, data: PromptUpdate) -> Prompt:
    _editable(prompt)
    for key, value in patch_values(data).items():
        setattr(prompt, key, value.strip() if isinstance(value, str) else value)
    db.commit()
    db.refresh(prompt)
    return prompt


def delete_prompt(db: Session, prompt: Prompt) -> None:
    db.delete(_editable(prompt))
    db.commit()


def draw(db: Session, user: User, language_id: int, genre: str | None = None) -> Prompt:
    """
    A random prompt for the language (and genre) from the shared and own ones.
    Prompts shown fewer times come first, so nothing repeats until the set is used up;
    then the set starts over, avoiding the prompt shown last if there is another one.
    """
    language = own_language(db, language_id, user)
    query = select(Prompt.id).where(_visible(user), Prompt.locale == language_key(language))
    if genre:
        query = query.where(Prompt.genre == genre)
    candidates = list(db.scalars(query))
    if not candidates:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NO_PROMPTS)
    shown = dict(
        db.execute(
            select(PromptSeen.prompt_id, func.count(PromptSeen.id))
            .where(PromptSeen.user_id == user.id, PromptSeen.prompt_id.in_(candidates))
            .group_by(PromptSeen.prompt_id)
        ).all()
    )
    fewest = min(shown.get(pid, 0) for pid in candidates)
    pool = [pid for pid in candidates if shown.get(pid, 0) == fewest]
    last = db.scalar(
        select(PromptSeen.prompt_id)
        .where(PromptSeen.user_id == user.id, PromptSeen.prompt_id.in_(candidates))
        .order_by(PromptSeen.shown_at.desc(), PromptSeen.id.desc())
        .limit(1)
    )
    if len(pool) > 1 and last in pool:
        pool.remove(last)
    elif pool == [last] and len(candidates) > 1:  # the last one is alone in its tier
        pool = [pid for pid in candidates if pid != last]
    chosen = random.choice(pool)
    db.add(PromptSeen(user_id=user.id, prompt_id=chosen, shown_at=utc_now()))
    db.commit()
    return db.get(Prompt, chosen)


# --- entries ----------------------------------------------------------------------------


def get_entry_or_404(db: Session, entry_id: int, user: User) -> WritingEntry:
    entry = db.scalar(
        select(WritingEntry)
        .join(Language)
        .where(WritingEntry.id == entry_id, Language.user_id == user.id)
    )
    if entry is None:
        raise _not_found()
    return entry


def list_entries(
    db: Session, user: User, language_id: int | None = None, status_: str | None = None
) -> list[WritingEntry]:
    query = select(WritingEntry).join(Language).where(Language.user_id == user.id)
    if language_id is not None:
        query = query.where(WritingEntry.language_id == language_id)
    if status_:
        query = query.where(WritingEntry.status == status_)
    return list(db.scalars(query.order_by(WritingEntry.updated_at.desc(), WritingEntry.id.desc())))


def create_entry(db: Session, user: User, data: WritingCreate) -> WritingEntry:
    own_language(db, data.language_id, user)
    now = utc_now()
    entry = WritingEntry(**data.model_dump(), revision=1, created_at=now, updated_at=now)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def update_entry(db: Session, entry: WritingEntry, data: WritingUpdate) -> WritingEntry:
    """Saves only over the revision the client saw; otherwise 409 and nothing changes."""
    values = patch_values(data, nullable=frozenset({"prompt_snapshot"}))
    expected = values.pop("revision")
    locked = db.scalar(select(WritingEntry).where(WritingEntry.id == entry.id).with_for_update())
    if locked.revision != expected:
        db.rollback()
        raise conflict(STALE)
    for key, value in values.items():
        setattr(locked, key, value)
    locked.revision += 1
    locked.updated_at = utc_now()
    db.commit()
    db.refresh(locked)
    return locked
