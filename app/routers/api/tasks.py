"""Tasks: filtered list with pages, today, CRUD, toggle and move to tomorrow."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.deps import CurrentUser, DbSession, get_owned_or_404
from app.models.planner import Task
from app.schemas.common import Page
from app.schemas.planner import TaskCreate, TaskFilters, TaskRead, TaskUpdate
from app.services import common, planner

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("/", response_model=Page[TaskRead], summary="Задачи (фильтры, поиск, 20 на страницу)")
def list_tasks(filters: Annotated[TaskFilters, Depends()], user: CurrentUser, db: DbSession):
    return planner.list_tasks(db, user, filters)


@router.post("/", response_model=TaskRead, status_code=status.HTTP_201_CREATED,
             summary="Создать задачу")  # fmt: skip
def create_task(data: TaskCreate, user: CurrentUser, db: DbSession):
    return planner.create_task(db, user, data)


# declared before /{task_id}
@router.get("/today", response_model=list[TaskRead], summary="Задачи на сегодня")
def today_tasks(user: CurrentUser, db: DbSession):
    return planner.today_tasks(db, user)


@router.get("/{task_id}", response_model=TaskRead, summary="Одна задача")
def read_task(task_id: int, user: CurrentUser, db: DbSession):
    return get_owned_or_404(db, Task, task_id, user)


@router.patch("/{task_id}", response_model=TaskRead, summary="Изменить задачу")
def update_task(task_id: int, data: TaskUpdate, user: CurrentUser, db: DbSession):
    return planner.update_task(db, user, get_owned_or_404(db, Task, task_id, user), data)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить задачу")
def delete_task(task_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, get_owned_or_404(db, Task, task_id, user))


@router.post("/{task_id}/toggle", response_model=TaskRead, summary="Отметить или снять сердечко")
def toggle_task(task_id: int, user: CurrentUser, db: DbSession):
    return planner.toggle_task(db, get_owned_or_404(db, Task, task_id, user))


@router.post("/{task_id}/move-tomorrow", response_model=TaskRead, summary="Перенести на завтра")
def move_tomorrow(task_id: int, user: CurrentUser, db: DbSession):
    return planner.move_tomorrow(db, user, get_owned_or_404(db, Task, task_id, user))
