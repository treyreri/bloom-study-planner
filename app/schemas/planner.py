"""Schemas for month plans and tasks."""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.planner import Priority
from app.schemas.garden import Stage
from app.schemas.study import SubjectBrief

MAX_FOCUS_GOALS = 3


def _clean_focus_goals(goals: list[str] | None) -> list[str] | None:
    if goals is None:
        return None
    goals = [goal.strip() for goal in goals if goal.strip()]
    if len(goals) > MAX_FOCUS_GOALS:
        raise ValueError(f"Не больше {MAX_FOCUS_GOALS} фокус-целей.")
    if any(len(goal) > 200 for goal in goals):
        raise ValueError("Каждая фокус-цель — не длиннее 200 символов.")
    return goals


class MonthPlanCreate(BaseModel):
    year: int = Field(ge=2000, le=2100, examples=[2026])
    month: int = Field(ge=1, le=12, examples=[11])
    title: str = Field(min_length=1, max_length=150, examples=["Ноябрь — сессия!"])
    main_goal: str = Field(default="", max_length=2000, examples=["Сдать все зачёты"])
    focus_goals: list[str] = Field(default_factory=list, examples=[["SQL", "Английский"]])
    flower_id: int | None = Field(
        default=None, description="Цветок месяца; по умолчанию — цветок сезона"
    )

    _goals = field_validator("focus_goals")(_clean_focus_goals)


class MonthPlanUpdate(BaseModel):
    """Year and month are fixed: tasks belong to a month by their date."""

    title: str | None = Field(default=None, min_length=1, max_length=150)
    main_goal: str | None = Field(default=None, max_length=2000)
    focus_goals: list[str] | None = None
    flower_id: int | None = None

    _goals = field_validator("focus_goals")(_clean_focus_goals)


class MonthPlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    year: int
    month: int
    title: str
    main_goal: str
    focus_goals: list[str]
    flower_id: int | None
    final_stage: Stage | None


class CalendarDay(BaseModel):
    date: dt.date
    total: int
    done: int


class MonthCalendar(BaseModel):
    id: int
    year: int
    month: int
    days: list[CalendarDay]


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200, examples=["Конспект лекции"])
    description: str = Field(default="", max_length=5000)
    date: dt.date
    priority: Priority = Priority.mid
    subject_id: int | None = None
    milestone_id: int | None = None
    month_plan_id: int | None = Field(
        default=None, description="Если не указан — план месяца по дате задачи (создаётся сам)"
    )


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    date: dt.date | None = None
    priority: Priority | None = None
    subject_id: int | None = None
    milestone_id: int | None = None
    month_plan_id: int | None = None
    is_done: bool | None = None


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    date: dt.date
    priority: Priority
    is_done: bool
    done_at: dt.datetime | None
    created_at: dt.datetime
    month_plan_id: int
    subject_id: int | None
    milestone_id: int | None = None
    subject: SubjectBrief | None


TaskOrdering = Literal["date", "-date", "priority", "-priority"]


class TaskFilters(BaseModel):
    """Query parameters of GET /tasks/ (collected through Depends)."""

    date: dt.date | None = None
    date_from: dt.date | None = Field(default=None, description="Неделя: от")
    date_to: dt.date | None = Field(default=None, description="Неделя: до")
    overdue: bool | None = Field(default=None, description="Невыполненные с датой до сегодня")
    subject_id: int | None = None
    priority: Priority | None = None
    is_done: bool | None = None
    month_plan_id: int | None = None
    milestone_id: int | None = None
    search: str | None = Field(default=None, max_length=200)
    ordering: TaskOrdering | None = None
    page: int = Field(default=1, ge=1)
