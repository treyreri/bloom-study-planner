"""Future Me letters (§3.18, §5.9). The text never leaves a sealed letter before its date."""

from fastapi import APIRouter, Depends, Response, status

from app.core.deps import CurrentUser, DbSession
from app.schemas.writing import LetterCreate, LetterMeta, LetterRead, LetterUpdate
from app.services import letters

CREATED = status.HTTP_201_CREATED
NO_CONTENT = status.HTTP_204_NO_CONTENT


def no_store(response: Response) -> None:
    """Letters are never kept by the browser or a proxy cache (back button included)."""
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/letters", tags=["future me"], dependencies=[Depends(no_store)])


@router.get("/", response_model=list[LetterMeta],
                    summary="Конверты: только метаданные, без текста")  # fmt: skip
def list_letters(user: CurrentUser, db: DbSession):
    return letters.list_letters(db, user)


@router.post("/", response_model=LetterRead, status_code=CREATED,
                     summary="Новый черновик письма")  # fmt: skip
def create_letter(data: LetterCreate, user: CurrentUser, db: DbSession):
    return letters.read(letters.create(db, user, data))


@router.get("/{letter_id}", response_model=LetterRead,
                    summary="Письмо; текст — только у черновика и открытого")  # fmt: skip
def read_letter(letter_id: int, user: CurrentUser, db: DbSession):
    return letters.read(letters.get_or_404(db, letter_id, user))


@router.patch("/{letter_id}", response_model=LetterRead,
                      summary="Изменить черновик (запечатанное — 403)")  # fmt: skip
def update_letter(letter_id: int, data: LetterUpdate, user: CurrentUser, db: DbSession):
    return letters.read(letters.update(db, user, letter_id, data))


@router.delete("/{letter_id}", status_code=NO_CONTENT, summary="Удалить черновик")
def delete_letter(letter_id: int, user: CurrentUser, db: DbSession):
    letters.delete(db, user, letter_id)


@router.post("/{letter_id}/seal", response_model=LetterMeta,
                     summary="Запечатать: дата фиксируется, изменения закрыты")  # fmt: skip
def seal_letter(letter_id: int, user: CurrentUser, db: DbSession):
    return letters.meta(letters.seal(db, user, letter_id))


@router.post("/{letter_id}/open", response_model=LetterRead,
                     summary="Открыть письмо: до unlock_at — 403")  # fmt: skip
def open_letter(letter_id: int, user: CurrentUser, db: DbSession):
    return letters.read(letters.open_letter(db, user, letter_id))
