"""Study timer sessions (spec §3.7) and Focus Mode sessions (spec §3.8)."""

from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutils import utc_now
from app.models.focus import FocusSession, FocusStatus, PomodoroSession
from app.models.planner import Task
from app.models.study import Subject
from app.models.user import User
from app.schemas.focus import FocusSessionCreate, PomodoroCreate
from app.services import events
from app.services.common import check_related

RECENT_LIMIT = 50


def list_sessions(db: Session, user: User) -> list[PomodoroSession]:
    return list(
        db.scalars(
            select(PomodoroSession)
            .where(PomodoroSession.user_id == user.id)
            .order_by(PomodoroSession.started_at.desc())
            .limit(RECENT_LIMIT)
        )
    )


def create_session(db: Session, user: User, data: PomodoroCreate) -> PomodoroSession:
    """A finished session is saved: started_at defaults to now minus its duration."""
    check_related(db, Subject, data.subject_id, user, "Нельзя использовать чужой предмет.")
    started_at = data.started_at or utc_now() - timedelta(minutes=data.duration_min)
    session = PomodoroSession(
        user_id=user.id, subject_id=data.subject_id, started_at=started_at,
        duration_min=data.duration_min,
    )  # fmt: skip
    db.add(session)
    db.commit()
    db.refresh(session)
    events.emit(db, user, "pomodoro")
    return session


# --- Focus Mode --------------------------------------------------------------------------


def focus_read(session: FocusSession) -> dict:
    data = {c: getattr(session, c) for c in (
        "id", "task_id", "planned_min", "actual_min", "started_at", "ended_at", "paused_at",
        "paused_total_sec", "status")}  # fmt: skip
    data["task_title"] = session.task.title if session.task else None
    return data


def list_focus(db: Session, user: User, session_status: FocusStatus | None = None) -> list[dict]:
    query = select(FocusSession).where(FocusSession.user_id == user.id)
    if session_status is not None:
        query = query.where(FocusSession.status == session_status)
    sessions = db.scalars(query.order_by(FocusSession.started_at.desc()).limit(RECENT_LIMIT))
    return [focus_read(s) for s in sessions]


def start_focus(db: Session, user: User, data: FocusSessionCreate) -> FocusSession:
    check_related(db, Task, data.task_id, user, "Нельзя использовать чужую задачу.")
    session = FocusSession(user_id=user.id, task_id=data.task_id, planned_min=data.planned_min,
                           started_at=utc_now(), status=FocusStatus.active)  # fmt: skip
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def _end_pause(session: FocusSession, now) -> None:
    if session.paused_at is not None:
        session.paused_total_sec += int((now - session.paused_at).total_seconds())
        session.paused_at = None


def toggle_pause(db: Session, session: FocusSession) -> FocusSession:
    """Pause an active session or continue a paused one."""
    now = utc_now()
    if session.status is FocusStatus.finished:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Сессия уже завершена.")
    if session.status is FocusStatus.active:
        session.paused_at = now
        session.status = FocusStatus.paused
    else:
        _end_pause(session, now)
        session.status = FocusStatus.active
    db.commit()
    db.refresh(session)
    return session


def finish_focus(db: Session, user: User, session: FocusSession) -> FocusSession:
    """Finish (also early): actual time = from start to now minus all pauses."""
    if session.status is FocusStatus.finished:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Сессия уже завершена.")
    now = utc_now()
    _end_pause(session, now)
    worked = (now - session.started_at).total_seconds() - session.paused_total_sec
    session.actual_min = max(0, int(worked // 60))
    session.ended_at = now
    session.status = FocusStatus.finished
    db.commit()
    db.refresh(session)
    events.emit(db, user, "focus")
    return session
