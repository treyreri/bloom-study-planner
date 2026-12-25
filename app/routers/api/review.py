"""Weekly Review (§3.15) and Gentle Reset (§3.22)."""

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.deps import CurrentUser, DbSession
from app.schemas.review import ResetState, ResetTasks, ResetTasksResult, WeeklyReview
from app.services import reset, review

router = APIRouter(tags=["review"])


@router.get("/review", response_model=WeeklyReview, summary="Итоги недели: статистика за неделю")
def weekly_review(
    user: CurrentUser,
    db: DbSession,
    week_start: Annotated[
        dt.date | None, Query(description="Любой день недели; по умолчанию — текущая")
    ] = None,
):
    return review.weekly_review(db, user, week_start)


@router.get("/reset", response_model=ResetState, tags=["reset"],
            summary="Нужен ли Gentle Reset, просроченные задачи, привычки")  # fmt: skip
def reset_state(user: CurrentUser, db: DbSession):
    return reset.reset_state(db, user)


@router.post("/reset/tasks", response_model=ResetTasksResult, tags=["reset"],
             summary="Перенести, оставить или удалить просроченные задачи")  # fmt: skip
def reset_tasks(data: ResetTasks, user: CurrentUser, db: DbSession):
    return reset.act_on_tasks(db, user, data)


@router.post("/reset/dismiss", status_code=status.HTTP_204_NO_CONTENT, tags=["reset"],
             summary="Мастер завершён или пропущен")  # fmt: skip
def reset_dismiss(user: CurrentUser, db: DbSession):
    reset.dismiss(db, user)
