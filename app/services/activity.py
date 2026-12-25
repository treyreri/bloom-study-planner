"""ActivityDay and the activity streak (spec §3.24.4).

A day counts when it has at least one meaningful action (events.ACTIVITY_EVENTS); visits,
page views, walking in the valley or moving decorations never count. The client cannot record
a day itself, and unchecking something later never removes a counted day.
"""

from datetime import date, timedelta

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.timeutils import local_today
from app.models.user import User
from app.models.valley import ActivityDay, ActivityEvent
from app.services.events import ACTIVITY_EVENTS

# runs of consecutive dates share (date - row_number): the "islands" technique, in the database
RUNS_SQL = text(
    """
    WITH days AS (
        SELECT date, date - CAST(ROW_NUMBER() OVER (ORDER BY date) AS integer) AS island
        FROM activity_days WHERE user_id = :user_id AND date <= :today
    )
    SELECT COUNT(*) AS length, MAX(date) AS last_day FROM days GROUP BY island
    """
)


def record(db: Session, user: User, event: str, today: date | None = None) -> bool:
    """Write today's ActivityDay once (INSERT … ON CONFLICT DO NOTHING); True if it is new."""
    if event not in ACTIVITY_EVENTS:
        return False
    stmt = (
        insert(ActivityDay)
        .values(user_id=user.id, date=today or local_today(), first_event=ActivityEvent(event))
        .on_conflict_do_nothing(constraint="uq_activity_days_user_date")
        .returning(ActivityDay.id)
    )
    created = db.execute(stmt).scalar() is not None
    db.commit()
    return created


def streaks(db: Session, user: User, today: date | None = None) -> tuple[int, int]:
    """(current, best): current = the run ending today or yesterday, otherwise 0."""
    today = today or local_today()
    runs = db.execute(RUNS_SQL, {"user_id": user.id, "today": today}).all()
    best = max((length for length, _ in runs), default=0)
    current = next((length for length, last in runs if last >= today - timedelta(days=1)), 0)
    return current, best


def current_streak(db: Session, user: User, today: date | None = None) -> int:
    return streaks(db, user, today)[0]


def days_in_month(db: Session, user: User, today: date | None = None) -> list[date]:
    today = today or local_today()
    first = today.replace(day=1)
    return list(db.scalars(
        select(ActivityDay.date).where(ActivityDay.user_id == user.id, ActivityDay.date >= first,
                                       ActivityDay.date <= today).order_by(ActivityDay.date)
    ))  # fmt: skip


def total_days(db: Session, user: User) -> int:
    return db.scalar(select(func.count(ActivityDay.id)).where(ActivityDay.user_id == user.id)) or 0
