"""Weekly reflections."""

from fastapi import APIRouter, status

from app.core.deps import CurrentUser, DbSession, get_owned_or_404
from app.models.diary import WeeklyReflection
from app.schemas.diary import ReflectionCreate, ReflectionRead, ReflectionUpdate
from app.services import common, diary

router = APIRouter(prefix="/reflections", tags=["diary"])


@router.get("/", response_model=list[ReflectionRead], summary="Лента рефлексий (новые сверху)")
def list_reflections(user: CurrentUser, db: DbSession):
    return diary.list_reflections(db, user)


@router.post("/", response_model=ReflectionRead, status_code=status.HTTP_201_CREATED,
             summary="Рефлексия недели (409, если за эту неделю уже есть)")  # fmt: skip
def create_reflection(data: ReflectionCreate, user: CurrentUser, db: DbSession):
    return diary.create_reflection(db, user, data)


@router.get("/{reflection_id}", response_model=ReflectionRead, summary="Одна рефлексия")
def read_reflection(reflection_id: int, user: CurrentUser, db: DbSession):
    return get_owned_or_404(db, WeeklyReflection, reflection_id, user)


@router.patch("/{reflection_id}", response_model=ReflectionRead, summary="Изменить рефлексию")
def update_reflection(
    reflection_id: int, data: ReflectionUpdate, user: CurrentUser, db: DbSession
):
    reflection = get_owned_or_404(db, WeeklyReflection, reflection_id, user)
    return diary.update_reflection(db, reflection, data)


@router.delete("/{reflection_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Удалить рефлексию")  # fmt: skip
def delete_reflection(reflection_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, get_owned_or_404(db, WeeklyReflection, reflection_id, user))
