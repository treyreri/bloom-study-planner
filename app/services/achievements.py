"""
Achievements and garden world unlocks (spec §3.10, §3.13). Awarded only here, on the server.

Rules are JSON from the reference tables:
- {"metric": "<name>", "count": N}: the metric reached N (metrics below, stage 10 adds more);
- {"event": "comeback"}: given when that event happens (the return after a break).
An achievement with a season can be earned only in that season (§3.12).
A world with an empty rule is open from the start.
"""

from collections.abc import Callable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.i18n import translate
from app.core.timeutils import local_today
from app.models.achievements import Achievement, UserAchievement
from app.models.focus import PomodoroSession
from app.models.garden import Season
from app.models.goals import Goal, GoalStatus, Milestone, MilestoneStatus
from app.models.habits import Habit
from app.models.journal import JournalEntry
from app.models.planner import MonthPlan
from app.models.routines import Routine, RoutineRun
from app.models.user import User
from app.models.wishlist import WishItem
from app.models.worlds import GardenWorld, UserDecor, UserWorld
from app.services import events, habits

Metric = Callable[[Session, User], int]


def _count(db: Session, query) -> int:
    return int(db.scalar(select(func.count()).select_from(query.subquery())) or 0)


def _bouquets(db: Session, user: User) -> int:
    return _count(db, select(MonthPlan.id).where(MonthPlan.user_id == user.id,
                                                 MonthPlan.final_stage.is_not(None)))  # fmt: skip


def _full_bouquets(db: Session, user: User) -> int:
    return _count(db, select(MonthPlan.id).where(MonthPlan.user_id == user.id,
                                                 MonthPlan.final_stage == "bloom"))  # fmt: skip


def _journal(db: Session, user: User) -> int:
    return _count(db, select(JournalEntry.id).where(JournalEntry.user_id == user.id))


def _journal_photos(db: Session, user: User) -> int:
    """Diary entries with at least one photo."""
    query = select(JournalEntry.id).where(
        JournalEntry.user_id == user.id, JournalEntry.photos.any()
    )
    return _count(db, query)


def _achievements(db: Session, user: User) -> int:
    return _count(db, select(UserAchievement.id).where(UserAchievement.user_id == user.id))


def _milestones(db: Session, user: User) -> int:
    return _count(db, select(Milestone.id).join(Goal).where(
        Goal.user_id == user.id, Milestone.status == MilestoneStatus.done))  # fmt: skip


def _goals(db: Session, user: User) -> int:
    return _count(db, select(Goal.id).where(Goal.user_id == user.id,
                                            Goal.status == GoalStatus.done))  # fmt: skip


def _pomodoro(db: Session, user: User) -> int:
    return _count(db, select(PomodoroSession.id).where(PomodoroSession.user_id == user.id))


def _wishes(db: Session, user: User) -> int:
    return _count(db, select(WishItem.id).where(WishItem.user_id == user.id))


def _habit_streak(db: Session, user: User) -> int:
    ids = list(db.scalars(select(Habit.id).where(Habit.user_id == user.id)))
    return max(habits.streaks(db, ids).values(), default=0)


def _evening_routines(db: Session, user: User) -> int:
    """Days on which an evening (moon-star) routine was done at least partly."""
    query = (
        select(RoutineRun.id)
        .join(Routine)
        .where(Routine.user_id == user.id, Routine.icon == "moon-star", RoutineRun.steps.any())
    )
    return _count(db, query)


METRICS: dict[str, Metric] = {
    "bouquets": _bouquets, "full_bouquets": _full_bouquets, "journal_entries": _journal,
    "journal_photo_entries": _journal_photos,
    "achievements": _achievements, "milestones_done": _milestones, "goals_done": _goals,
    "pomodoro_sessions": _pomodoro, "wishes": _wishes, "habit_streak": _habit_streak,
    "evening_routines": _evening_routines,
}  # fmt: skip

# for hints "Откроется: 2 собранных букета" (plural forms for 1 / 2–4 / 5+)
METRIC_LABELS = {
    "bouquets": ("собранный букет", "собранных букета", "собранных букетов"),
    "full_bouquets": ("полный букет", "полных букета", "полных букетов"),
    "journal_entries": ("запись в дневнике", "записи в дневнике", "записей в дневнике"),
    "journal_photo_entries": ("запись с фото", "записи с фото", "записей с фото"),
    "achievements": ("достижение", "достижения", "достижений"),
    "milestones_done": ("пройденный этап цели", "пройденных этапа цели", "пройденных этапов цели"),
    "goals_done": ("достигнутая цель", "достигнутые цели", "достигнутых целей"),
    "pomodoro_sessions": ("сессия таймера", "сессии таймера", "сессий таймера"),
    "wishes": ("желание в Wishlist", "желания в Wishlist", "желаний в Wishlist"),
    "habit_streak": ("день подряд у привычки", "дня подряд у привычки", "дней подряд у привычки"),
    "evening_routines": ("вечерняя рутина", "вечерние рутины", "вечерних рутин"),
}  # fmt: skip


def plural(n: int, forms: tuple[str, str, str]) -> str:
    n100, n10 = abs(n) % 100, abs(n) % 10
    if n10 == 1 and n100 != 11:
        return forms[0]
    if 2 <= n10 <= 4 and not 12 <= n100 <= 14:
        return forms[1]
    return forms[2]


def rule_text(rule: dict) -> str:
    """Unlock hint in the interface language: texts live in static/locales (keys rules.*);
    METRIC_LABELS stays as the Russian fallback for metrics without a locale key."""
    if not rule:
        return translate("rules.open")
    if "event" in rule:
        key = f"rules.{rule['event']}"
        text = translate(key)
        return rule["event"] if text == key else text
    count = int(rule.get("count", 1))
    metric = rule.get("metric", "")
    text = translate(f"rules.{metric}", count=count)
    if text != f"rules.{metric}":
        return text
    forms = METRIC_LABELS.get(metric, ("", "", ""))
    return f"{count} {plural(count, forms)}".strip()


class Metrics:
    """Metric values computed on demand, once per check."""

    def __init__(self, db: Session, user: User) -> None:
        self.db, self.user, self.values = db, user, {}

    def __getitem__(self, name: str) -> int:
        if name not in self.values:
            metric = METRICS.get(name)
            self.values[name] = metric(self.db, self.user) if metric else 0
        return self.values[name]

    def forget(self, name: str) -> None:
        self.values.pop(name, None)


def progress(rule: dict, metrics: Metrics) -> dict | None:
    if "metric" not in rule:
        return None
    needed = int(rule.get("count", 1))
    return {"current": min(metrics[rule["metric"]], needed), "needed": needed}


def rule_met(rule: dict, metrics: Metrics, event: str | None) -> bool:
    if not rule:
        return True
    if "event" in rule:
        return rule["event"] == event
    return metrics[rule.get("metric", "")] >= int(rule.get("count", 1))


def _current_season_id(db: Session) -> int | None:
    month = local_today().month
    for season in db.scalars(select(Season)):
        if season.contains(month):
            return season.id
    return None


def check(db: Session, user: User, event: str | None = None) -> list[dict]:
    """Give every achievement and world whose rule is met now; returns the new rewards."""
    metrics = Metrics(db, user)
    rewards: list[dict] = []
    earned = set(db.scalars(select(UserAchievement.achievement_id)
                            .where(UserAchievement.user_id == user.id)))  # fmt: skip
    season_id = None
    dirty = False
    changed = True
    while changed:  # an achievement may complete the "N achievements" rule of another
        changed = False
        for ach in db.scalars(select(Achievement).order_by(Achievement.id)):
            if ach.id in earned:
                continue
            if ach.season_id is not None:
                season_id = season_id or _current_season_id(db)
                if ach.season_id != season_id:
                    continue
            if not rule_met(ach.rule, metrics, event):
                continue
            db.add(UserAchievement(user_id=user.id, achievement_id=ach.id))
            earned.add(ach.id)
            reward = {"type": "achievement", "code": ach.code, "title": ach.title, "decor": None}
            if ach.reward_decor is not None:
                db.add(UserDecor(user_id=user.id, decor_id=ach.reward_decor_id,
                                 source=f"achievement:{ach.code}"))  # fmt: skip
                reward["decor"] = ach.reward_decor.title
            rewards.append(reward)
            metrics.forget("achievements")
            dirty = True
            changed = True
        db.flush()

    opened = set(db.scalars(select(UserWorld.world_id).where(UserWorld.user_id == user.id)))
    for world in db.scalars(select(GardenWorld).order_by(GardenWorld.order)):
        if world.id not in opened and rule_met(world.unlock_rule, metrics, None):
            db.add(UserWorld(user_id=user.id, world_id=world.id))
            dirty = True
            if world.unlock_rule:
                rewards.append({"type": "world", "code": world.theme, "title": world.title})
    if dirty:
        db.commit()
    return rewards


def _on_event(db: Session, user: User, event: str) -> list[dict]:
    return check(db, user, event)


events.register(_on_event)
