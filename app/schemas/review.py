"""Schemas for Weekly Review («итоги недели», §3.15) and Gentle Reset (§3.22)."""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.diary import ReflectionRead
from app.schemas.planner import TaskRead


class ReviewHabit(BaseModel):
    id: int
    title: str
    emoji: str
    checks: int = Field(description="Отметок за неделю")
    streak: int


class ReviewGoal(BaseModel):
    id: int
    title: str
    progress: int
    milestones_done: int
    milestones_total: int


class ReviewMemory(BaseModel):
    id: int
    title: str
    date: dt.date


class ReviewAchievement(BaseModel):
    code: str
    title: str
    earned_at: dt.datetime


class WeeklyReview(BaseModel):
    week_start: dt.date
    week_end: dt.date
    tasks_done: int
    tasks_total: int
    habits: list[ReviewHabit]
    goals: list[ReviewGoal]
    memories: list[ReviewMemory]
    achievements: list[ReviewAchievement] = Field(default_factory=list)
    pomodoro_minutes: int
    focus_minutes: int
    reflection: ReflectionRead | None


class ResetHabit(BaseModel):
    id: int
    title: str
    emoji: str
    is_active: bool


class ResetState(BaseModel):
    needed: bool = Field(description="Был перерыв дольше RESET_AFTER_DAYS")
    last_active_at: dt.datetime | None
    days_away: int
    overdue_tasks: list[TaskRead]
    habits: list[ResetHabit]


class ResetTasks(BaseModel):
    action: Literal["move", "keep", "delete"]
    task_ids: list[int] = Field(min_length=1, max_length=500)
    date: dt.date | None = Field(default=None, description="Для move; по умолчанию — сегодня")


class ResetTasksResult(BaseModel):
    action: str
    count: int
