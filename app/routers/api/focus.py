"""Study timer («Учебный таймер», API name pomodoro) and Focus Mode («Режим концентрации»)."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.deps import CurrentUser, DbSession, get_owned_or_404
from app.models.focus import FocusSession, FocusStatus, PomodoroSession
from app.schemas.focus import (
    FocusSessionCreate,
    FocusSessionRead,
    FocusStats,
    Period,
    PomodoroCreate,
    PomodoroRead,
    PomodoroStats,
)
from app.services import common, focus, stats

router = APIRouter(prefix="/pomodoro", tags=["focus"])
sessions = APIRouter(prefix="/focus-sessions", tags=["focus"])


@router.get("/", response_model=list[PomodoroRead], summary="Последние сессии учебного таймера")
def list_sessions(user: CurrentUser, db: DbSession):
    return focus.list_sessions(db, user)


@router.post("/", response_model=PomodoroRead, status_code=status.HTTP_201_CREATED,
             summary="Сохранить завершённую сессию")  # fmt: skip
def create_session(data: PomodoroCreate, user: CurrentUser, db: DbSession):
    return focus.create_session(db, user, data)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Удалить сессию (как в старом приложении)")  # fmt: skip
def delete_session(session_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, get_owned_or_404(db, PomodoroSession, session_id, user))


@router.get("/stats", response_model=PomodoroStats, summary="Минуты по предметам и дням")
def pomodoro_stats(user: CurrentUser, db: DbSession, period: Annotated[Period, Query()] = "week"):
    return stats.pomodoro_stats(db, user, period)


@sessions.get("/", response_model=list[FocusSessionRead], summary="Сессии режима концентрации")
def list_focus(
    user: CurrentUser, db: DbSession,
    status_: Annotated[FocusStatus | None, Query(alias="status")] = None,
):  # fmt: skip
    return focus.list_focus(db, user, status_)


@sessions.post("/", response_model=FocusSessionRead, status_code=status.HTTP_201_CREATED,
               summary="Начать сессию по задаче")  # fmt: skip
def start_focus(data: FocusSessionCreate, user: CurrentUser, db: DbSession):
    return focus.focus_read(focus.start_focus(db, user, data))


@sessions.get("/stats", response_model=FocusStats, summary="Время по задачам")
def focus_stats(user: CurrentUser, db: DbSession, period: Annotated[Period, Query()] = "week"):
    return stats.focus_stats(db, user, period)


@sessions.get("/{session_id}", response_model=FocusSessionRead, summary="Одна сессия")
def read_focus(session_id: int, user: CurrentUser, db: DbSession):
    return focus.focus_read(get_owned_or_404(db, FocusSession, session_id, user))


@sessions.post("/{session_id}/pause", response_model=FocusSessionRead,
               summary="Пауза / продолжение")  # fmt: skip
def pause_focus(session_id: int, user: CurrentUser, db: DbSession):
    session = get_owned_or_404(db, FocusSession, session_id, user)
    return focus.focus_read(focus.toggle_pause(db, session))


@sessions.post("/{session_id}/finish", response_model=FocusSessionRead,
               summary="Завершить (в том числе досрочно)")  # fmt: skip
def finish_focus(session_id: int, user: CurrentUser, db: DbSession):
    session = get_owned_or_404(db, FocusSession, session_id, user)
    return focus.focus_read(focus.finish_focus(db, user, session))
