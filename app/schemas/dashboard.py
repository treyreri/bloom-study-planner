"""Schema of GET /dashboard: everything the "Today" page needs in one request."""

import datetime as dt

from pydantic import BaseModel

from app.schemas.garden import MonthGarden
from app.schemas.journal import JournalRead
from app.schemas.planner import TaskRead
from app.schemas.study import DeadlineUpcoming
from app.schemas.valley import StreakInfo


class QuoteOut(BaseModel):
    text: str
    author: str


class HabitToday(BaseModel):
    id: int
    title: str
    emoji: str
    checked: bool
    streak: int


class MonthToday(BaseModel):
    id: int | None
    year: int
    month: int
    title: str
    main_goal: str
    garden: MonthGarden


class Dashboard(BaseModel):
    date: dt.date
    name: str
    quote: QuoteOut
    tasks_today: list[TaskRead]
    tasks_done: int
    next_deadline: DeadlineUpcoming | None
    habits_today: list[HabitToday]
    month: MonthToday
    focus_minutes_today: int
    focus_minutes_week: int
    on_this_day: list[JournalRead] = []
    reset_needed: bool = False
    streak: StreakInfo | None = None
