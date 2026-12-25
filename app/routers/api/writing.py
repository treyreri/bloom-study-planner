"""Writing prompts and entries (§3.13)."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.deps import CurrentUser, DbSession
from app.schemas.writing import (
    Genre,
    PromptCreate,
    PromptDraw,
    PromptRead,
    PromptUpdate,
    WritingCreate,
    WritingRead,
    WritingUpdate,
)
from app.services import common, writing
from app.services import prompts as prompt_service

CREATED = status.HTTP_201_CREATED
NO_CONTENT = status.HTTP_204_NO_CONTENT


prompts = APIRouter(prefix="/prompts", tags=["writing"])
entries = APIRouter(prefix="/writing", tags=["writing"])


# --- prompts ----------------------------------------------------------------------------


@prompts.get("/", response_model=list[PromptRead], summary="Вопросы: общие и свои")
def list_prompts(
    user: CurrentUser,
    db: DbSession,
    locale: Annotated[str | None, Query(max_length=20)] = None,
    genre: Genre | None = None,
):
    return prompt_service.list_prompts(db, user, locale, genre)


@prompts.post("/", response_model=PromptRead, status_code=CREATED, summary="Свой вопрос")
def create_prompt(data: PromptCreate, user: CurrentUser, db: DbSession):
    return prompt_service.prompt_read(prompt_service.create_prompt(db, user, data), user)


@prompts.post("/draw", response_model=PromptRead,
              summary="«Предложить тему»: случайный вопрос без повторов")  # fmt: skip
def draw_prompt(data: PromptDraw, user: CurrentUser, db: DbSession):
    return prompt_service.prompt_read(
        prompt_service.draw(db, user, data.language_id, data.genre), user
    )


@prompts.get("/{prompt_id}", response_model=PromptRead, summary="Один вопрос: общий или свой")
def read_prompt(prompt_id: int, user: CurrentUser, db: DbSession):
    return prompt_service.prompt_read(prompt_service.get_prompt_or_404(db, prompt_id, user), user)


@prompts.patch("/{prompt_id}", response_model=PromptRead,
               summary="Изменить свой вопрос (общие — 403)")  # fmt: skip
def update_prompt(prompt_id: int, data: PromptUpdate, user: CurrentUser, db: DbSession):
    prompt = prompt_service.get_prompt_or_404(db, prompt_id, user)
    return prompt_service.prompt_read(prompt_service.update_prompt(db, prompt, data), user)


@prompts.delete("/{prompt_id}", status_code=NO_CONTENT, summary="Удалить свой вопрос")
def delete_prompt(prompt_id: int, user: CurrentUser, db: DbSession):
    prompt_service.delete_prompt(db, prompt_service.get_prompt_or_404(db, prompt_id, user))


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
