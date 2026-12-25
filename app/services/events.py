"""
One place that reacts to meaningful user actions (spec §5.10).

Services call `emit(db, user, event)` after their own commit, for example when a task is
marked done or a habit is checked. Handlers are added stage by stage:
achievements (stage 9), ActivityDay + Starlight Valley unlocks (stage 10).
Nothing here is reachable from the client directly.
"""

from collections.abc import Callable

from sqlalchemy.orm import Session

from app.models.user import User

# events that count as meaningful activity for the streak (spec §3.24.4)
ACTIVITY_EVENTS = frozenset(
    {"task", "habit", "routine", "pomodoro", "focus", "journal", "reflection", "milestone"}
)

Handler = Callable[[Session, User, str], list[dict]]
_handlers: list[Handler] = []


def register(handler: Handler, first: bool = False) -> Handler:
    """Add a handler; `first` puts it before the others (the activity day is recorded first)."""
    if first:
        _handlers.insert(0, handler)
    else:
        _handlers.append(handler)
    return handler


def emit(db: Session, user: User, event: str) -> list[dict]:
    """Run every handler; returns the rewards they report (new achievements, territories…)."""
    rewards: list[dict] = []
    for handler in _handlers:
        rewards.extend(handler(db, user, event))
    return rewards
