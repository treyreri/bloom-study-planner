"""Writing prompts and entries (§3.13) and Future Me letters (§3.18, §5.9)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.deps import CurrentUser, DbSession
from app.schemas.writing import (
    Genre,
    LetterCreate,
    LetterMeta,
    LetterRead,
    LetterUpdate,
    PromptCreate,
    PromptDraw,
    PromptRead,
    PromptUpdate,
    WritingCreate,
    WritingRead,
    WritingUpdate,
)
from app.services import common, letters, writing

CREATED = status.HTTP_201_CREATED
NO_CONTENT = status.HTTP_204_NO_CONTENT


def no_store(response: Response) -> None:
    """Letters are never kept by the browser or a proxy cache (back button included)."""
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


prompts = APIRouter(prefix="/prompts", tags=["writing"])
entries = APIRouter(prefix="/writing", tags=["writing"])
letters_router = APIRouter(prefix="/letters", tags=["future me"], dependencies=[Depends(no_store)])


# --- prompts ----------------------------------------------------------------------------


@prompts.get("/", response_model=list[PromptRead], summary="Вопросы: общие и свои")
def list_prompts(
    user: CurrentUser,
    db: DbSession,
    locale: Annotated[str | None, Query(max_length=20)] = None,
    genre: Genre | None = None,
):
    return writing.list_prompts(db, user, locale, genre)


@prompts.post("/", response_model=PromptRead, status_code=CREATED, summary="Свой вопрос")
def create_prompt(data: PromptCreate, user: CurrentUser, db: DbSession):
    return writing.prompt_read(writing.create_prompt(db, user, data), user)


@prompts.post("/draw", response_model=PromptRead,
              summary="«Предложить тему»: случайный вопрос без повторов")  # fmt: skip
def draw_prompt(data: PromptDraw, user: CurrentUser, db: DbSession):
    return writing.prompt_read(writing.draw(db, user, data.language_id, data.genre), user)


@prompts.patch("/{prompt_id}", response_model=PromptRead,
               summary="Изменить свой вопрос (общие — 403)")  # fmt: skip
def update_prompt(prompt_id: int, data: PromptUpdate, user: CurrentUser, db: DbSession):
    prompt = writing.get_prompt_or_404(db, prompt_id, user)
    return writing.prompt_read(writing.update_prompt(db, prompt, data), user)


@prompts.delete("/{prompt_id}", status_code=NO_CONTENT, summary="Удалить свой вопрос")
def delete_prompt(prompt_id: int, user: CurrentUser, db: DbSession):
    writing.delete_prompt(db, writing.get_prompt_or_404(db, prompt_id, user))


# --- entries ----------------------------------------------------------------------------


@entries.get("/", response_model=list[WritingRead], summary="Архив текстов")
def list_entries(
    user: CurrentUser,
    db: DbSession,
    language_id: int | None = None,
    status_: Annotated[str | None, Query(alias="status", pattern="^(draft|done)$")] = None,
):
    return writing.list_entries(db, user, language_id, status_)


@entries.post("/", response_model=WritingRead, status_code=CREATED, summary="Новый текст")
def create_entry(data: WritingCreate, user: CurrentUser, db: DbSession):
    return writing.create_entry(db, user, data)


@entries.get("/{entry_id}", response_model=WritingRead, summary="Один текст")
def read_entry(entry_id: int, user: CurrentUser, db: DbSession):
    return writing.get_entry_or_404(db, entry_id, user)


@entries.patch("/{entry_id}", response_model=WritingRead,
               summary="Сохранить; устаревшая revision — 409")  # fmt: skip
def update_entry(entry_id: int, data: WritingUpdate, user: CurrentUser, db: DbSession):
    return writing.update_entry(db, writing.get_entry_or_404(db, entry_id, user), data)


@entries.delete("/{entry_id}", status_code=NO_CONTENT, summary="Удалить текст")
def delete_entry(entry_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, writing.get_entry_or_404(db, entry_id, user))


# --- letters ----------------------------------------------------------------------------


@letters_router.get("/", response_model=list[LetterMeta],
                    summary="Конверты: только метаданные, без текста")  # fmt: skip
def list_letters(user: CurrentUser, db: DbSession):
    return letters.list_letters(db, user)


@letters_router.post("/", response_model=LetterRead, status_code=CREATED,
                     summary="Новый черновик письма")  # fmt: skip
def create_letter(data: LetterCreate, user: CurrentUser, db: DbSession):
    return letters.read(letters.create(db, user, data))


@letters_router.get("/{letter_id}", response_model=LetterRead,
                    summary="Письмо; текст — только у черновика и открытого")  # fmt: skip
def read_letter(letter_id: int, user: CurrentUser, db: DbSession):
    return letters.read(letters.get_or_404(db, letter_id, user))


@letters_router.patch("/{letter_id}", response_model=LetterRead,
                      summary="Изменить черновик (запечатанное — 403)")  # fmt: skip
def update_letter(letter_id: int, data: LetterUpdate, user: CurrentUser, db: DbSession):
    return letters.read(letters.update(db, user, letter_id, data))


@letters_router.delete("/{letter_id}", status_code=NO_CONTENT, summary="Удалить черновик")
def delete_letter(letter_id: int, user: CurrentUser, db: DbSession):
    letters.delete(db, user, letter_id)


@letters_router.post("/{letter_id}/seal", response_model=LetterMeta,
                     summary="Запечатать: дата фиксируется, изменения закрыты")  # fmt: skip
def seal_letter(letter_id: int, user: CurrentUser, db: DbSession):
    return letters.meta(letters.seal(db, user, letter_id))


@letters_router.post("/{letter_id}/open", response_model=LetterRead,
                     summary="Открыть письмо: до unlock_at — 403")  # fmt: skip
def open_letter(letter_id: int, user: CurrentUser, db: DbSession):
    return letters.read(letters.open_letter(db, user, letter_id))
