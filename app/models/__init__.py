"""All models, imported here so Alembic and SQLAdmin see the full metadata."""

from app.models.admissions import Application, DocumentItem
from app.models.bag import BagItem, SubjectItem
from app.models.braindump import BrainDumpItem, ConvertType
from app.models.diary import WeeklyReflection
from app.models.focus import FocusSession, FocusStatus, PomodoroSession
from app.models.garden import Flower, Season
from app.models.goals import Goal, GoalStatus, Milestone, MilestoneStatus
from app.models.habits import Habit, HabitCheck
from app.models.journal import JournalEntry, JournalPhoto, Tag
from app.models.learning import Example, Language, Practice, Term, Topic, Track, Word
from app.models.letters import Letter
from app.models.planner import MonthPlan, Priority, Quote, Task
from app.models.routines import Routine, RoutineRun, RoutineStep
from app.models.study import Deadline, DeadlineKind, ScheduleSlot, Subject
from app.models.user import Profile, User
from app.models.wishlist import WishCategory, WishItem, WishStatus
from app.models.writing import Prompt, PromptSeen, WritingEntry

__all__ = [
    "Application", "DocumentItem", "BagItem", "SubjectItem",
    "Example", "Language", "Practice", "Term", "Topic", "Track", "Word",
    "Letter", "Prompt", "PromptSeen", "WritingEntry",
    "BrainDumpItem", "ConvertType", "JournalEntry", "JournalPhoto", "Tag", "WishCategory",
    "WishItem", "WishStatus", "FocusSession", "FocusStatus", "Goal", "GoalStatus", "Milestone",
    "MilestoneStatus", "Routine", "RoutineRun", "RoutineStep",
    "Deadline", "DeadlineKind", "Flower", "Habit", "HabitCheck", "MonthPlan", "PomodoroSession",
    "Priority", "Profile", "Quote", "ScheduleSlot", "Season", "Subject", "Task", "User",
    "WeeklyReflection",
]  # fmt: skip
