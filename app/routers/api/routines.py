"""Routines with nested steps, step checks and steps → tasks (spec §3.6, §5.4)."""

from fastapi import APIRouter, status

from app.core.deps import CurrentUser, DbSession, get_owned_or_404
from app.models.routines import Routine
from app.schemas.routines import (
    RoutineCreate,
    RoutineRead,
    RoutineTasks,
    RoutineToTasks,
    RoutineUpdate,
    StepCheckResult,
)
from app.services import common, routines

router = APIRouter(prefix="/routines", tags=["routines"])


@router.get("/", response_model=list[RoutineRead], summary="Рутины с отметками за сегодня")
def list_routines(user: CurrentUser, db: DbSession):
    return routines.list_routines(db, user)


@router.post("/", response_model=RoutineRead, status_code=status.HTTP_201_CREATED,
             summary="Создать рутину со шагами")  # fmt: skip
def create_routine(data: RoutineCreate, user: CurrentUser, db: DbSession):
    return routines.routine_read(db, routines.create_routine(db, user, data))


@router.get("/{routine_id}", response_model=RoutineRead, summary="Одна рутина")
def read_routine(routine_id: int, user: CurrentUser, db: DbSession):
    return routines.routine_read(db, get_owned_or_404(db, Routine, routine_id, user))


@router.patch("/{routine_id}", response_model=RoutineRead,
              summary="Изменить рутину (steps заменяет список шагов)")  # fmt: skip
def update_routine(routine_id: int, data: RoutineUpdate, user: CurrentUser, db: DbSession):
    routine = get_owned_or_404(db, Routine, routine_id, user)
    return routines.routine_read(db, routines.update_routine(db, user, routine, data))


@router.delete("/{routine_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить рутину")
def delete_routine(routine_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, get_owned_or_404(db, Routine, routine_id, user))


@router.post("/{routine_id}/steps/{step_id}/check", response_model=StepCheckResult,
             summary="Отметить шаг за сегодня (повторный вызов снимает отметку)")  # fmt: skip
def check_step(routine_id: int, step_id: int, user: CurrentUser, db: DbSession):
    routine = get_owned_or_404(db, Routine, routine_id, user)
    return routines.check_step(db, user, routine, step_id)


@router.post("/{routine_id}/to-tasks", response_model=RoutineTasks,
             status_code=status.HTTP_201_CREATED, summary="Добавить шаги как задачи на дату")  # fmt: skip
def to_tasks(routine_id: int, data: RoutineToTasks, user: CurrentUser, db: DbSession):
    routine = get_owned_or_404(db, Routine, routine_id, user)
    return {"tasks": routines.to_tasks(db, user, routine, data)}
