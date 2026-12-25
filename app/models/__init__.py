"""All models, imported here so Alembic and SQLAdmin see the full metadata."""

from app.models.achievements import Achievement, AchievementCategory, UserAchievement
from app.models.braindump import BrainDumpItem, ConvertType
from app.models.diary import WeeklyReflection
from app.models.focus import FocusSession, FocusStatus, PomodoroSession
from app.models.garden import Flower, Season
from app.models.goals import Goal, GoalStatus, Milestone, MilestoneStatus
from app.models.habits import Habit, HabitCheck
from app.models.journal import JournalEntry, JournalPhoto, Tag
from app.models.planner import MonthPlan, Priority, Quote, Task
from app.models.routines import Routine, RoutineRun, RoutineStep
from app.models.study import Deadline, DeadlineKind, ScheduleSlot, Subject
from app.models.user import Profile, User
from app.models.valley import (
    ActivityDay,
    ActivityEvent,
    GameWorld,
    ObjectKind,
    Territory,
    UserTerritory,
    UserWorldObject,
    WorldObject,
)
from app.models.wishlist import WishCategory, WishItem, WishStatus
from app.models.worlds import (
    Decor,
    DecorKind,
    GardenWorld,
    MemoryLink,
    SeasonCollection,
    UserDecor,
    UserWorld,
)

__all__ = [
    "BrainDumpItem", "ConvertType", "JournalEntry", "JournalPhoto", "Tag", "WishCategory",
    "WishItem", "WishStatus", "FocusSession", "FocusStatus", "Goal", "GoalStatus", "Milestone",
    "MilestoneStatus", "Routine", "RoutineRun", "RoutineStep", "Achievement",
    "AchievementCategory", "UserAchievement", "Decor", "DecorKind", "GardenWorld", "MemoryLink",
    "SeasonCollection", "UserDecor", "UserWorld", "ActivityDay", "ActivityEvent", "GameWorld",
    "ObjectKind", "Territory", "UserTerritory", "UserWorldObject", "WorldObject",
    "Deadline", "DeadlineKind", "Flower", "Habit", "HabitCheck", "MonthPlan", "PomodoroSession",
    "Priority", "Profile", "Quote", "ScheduleSlot", "Season", "Subject", "Task", "User",
    "WeeklyReflection",
]  # fmt: skip
