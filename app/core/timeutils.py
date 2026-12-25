"""Current time and "today" in the configured TIME_ZONE (timestamps themselves are UTC)."""

from datetime import UTC, date, datetime

from app.core.config import settings


def utc_now() -> datetime:
    return datetime.now(UTC)


def local_today() -> date:
    """Today's date in TIME_ZONE: used for today's tasks, overdue tasks and streaks."""
    return datetime.now(settings.tz).date()
