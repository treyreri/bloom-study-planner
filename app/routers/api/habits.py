"""Habits: CRUD, daily check (a second call removes it) and the streak."""

from typing import Annotated

from fastapi import APIRouter, Body, Query, status

from app.core.deps import CurrentUser, DbSession, get_owned_or_404
from app.models.habits import Habit
from app.schemas.habits import (
    HabitCheckIn,
    HabitCheckResult,
    HabitCreate,
    HabitRead,
    HabitStreak,
    HabitUpdate,
)
from app.services import common, habits

router = APIRouter(prefix="/habits", tags=["habits"])


@router.get("/", response_model=list[HabitRead], summary="Привычки с отметками за месяц")
def list_habits(
    user: CurrentUser,
    db: DbSession,
    year: Annotated[int | None, Query(ge=2000, le=2100)] = None,
    month: Annotated[int | None, Query(ge=1, le=12)] = None,
):
    """`year` and `month` choose the month of the `checks` grid (default: the current one)."""
    return habits.list_habits(db, user, year, month)


@router.post("/", response_model=HabitRead, status_code=status.HTTP_201_CREATED,
             summary="Создать привычку")  # fmt: skip
def create_habit(data: HabitCreate, user: CurrentUser, db: DbSession):
    return habits.habit_read(db, habits.create_habit(db, user, data))


@router.get("/{habit_id}", response_model=HabitRead, summary="Одна привычка")
def read_habit(habit_id: int, user: CurrentUser, db: DbSession):
    return habits.habit_read(db, get_owned_or_404(db, Habit, habit_id, user))


@router.patch("/{habit_id}", response_model=HabitRead, summary="Изменить или поставить на паузу")
def update_habit(habit_id: int, data: HabitUpdate, user: CurrentUser, db: DbSession):
    habit = habits.update_habit(db, get_owned_or_404(db, Habit, habit_id, user), data)
    return habits.habit_read(db, habit)


@router.delete("/{habit_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить привычку")
def delete_habit(habit_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, get_owned_or_404(db, Habit, habit_id, user))


@router.post("/{habit_id}/check", response_model=HabitCheckResult,
             summary="Отметить день (повторный вызов снимает отметку)")  # fmt: skip
def check_habit(
    habit_id: int,
    user: CurrentUser,
    db: DbSession,
    data: Annotated[HabitCheckIn | None, Body()] = None,
):
    habit = get_owned_or_404(db, Habit, habit_id, user)
    return habits.toggle_check(db, habit, data.date if data else None)


@router.get("/{habit_id}/streak", response_model=HabitStreak, summary="Текущая серия")
def habit_streak(habit_id: int, user: CurrentUser, db: DbSession):
    habit = get_owned_or_404(db, Habit, habit_id, user)
    return {"habit_id": habit.id, "streak": habits.streak(db, habit.id)}
