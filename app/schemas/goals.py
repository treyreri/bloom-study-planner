"""Schemas for goals, milestones and the goal journey (spec §3.19)."""

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field

from app.models.goals import GoalStatus, MilestoneStatus


class GoalCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200, examples=["Сдать ЕГЭ по математике на 90+"])
    description: str = Field(default="", max_length=5000)
    start_date: dt.date | None = Field(default=None, description="По умолчанию — сегодня")
    due_date: dt.date | None = None
    status: GoalStatus = GoalStatus.active
    month_plan_id: int | None = None
    long_term: bool = Field(default=False, description="Вкладка «Долгосрочные»")
    initial: float | None = Field(default=None, description="Измеримая цель: исходное значение")
    current: float | None = Field(default=None, description="Текущее (по умолчанию — исходное)")
    target: float | None = Field(default=None, description="Целевое значение (не равно исходному)")
    unit: str = Field(default="", max_length=30, examples=["кг"])


class GoalUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    start_date: dt.date | None = None
    due_date: dt.date | None = None
    status: GoalStatus | None = None
    month_plan_id: int | None = None
    long_term: bool | None = None
    initial: float | None = None
    current: float | None = None
    target: float | None = None
    unit: str | None = Field(default=None, max_length=30)


class GoalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    start_date: dt.date
    due_date: dt.date | None
    status: GoalStatus
    month_plan_id: int | None
    created_at: dt.datetime
    long_term: bool = False
    initial: float | None = None
    current: float | None = None
    target: float | None = None
    unit: str = ""
    measurable: bool = False
    progress: int = Field(
        0, description="Измеримая цель — по значениям, иначе доля завершённых этапов (0–100)"
    )
    milestones_done: int = 0
    milestones_total: int = 0


class MilestoneCreate(BaseModel):
    goal_id: int
    title: str = Field(min_length=1, max_length=200, examples=["Решить 10 вариантов"])
    description: str = Field(default="", max_length=5000)
    start_date: dt.date | None = None
    due_date: dt.date | None = None
    status: MilestoneStatus = MilestoneStatus.todo
    notes: str = Field(default="", max_length=5000)
    order: int | None = Field(default=None, description="По умолчанию — в конец пути")


class MilestoneUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    start_date: dt.date | None = None
    due_date: dt.date | None = None
    status: MilestoneStatus | None = None
    notes: str | None = Field(default=None, max_length=5000)
    order: int | None = None


class MilestoneTask(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    date: dt.date
    is_done: bool


class MilestoneRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    goal_id: int
    title: str
    description: str
    start_date: dt.date | None
    due_date: dt.date | None
    status: MilestoneStatus
    notes: str
    order: int
    progress: int = Field(0, description="Процент выполненных связанных задач")
    tasks_done: int = 0
    tasks_total: int = 0
    tasks: list[MilestoneTask] = Field(default_factory=list)


class GoalJourney(BaseModel):
    goal: GoalRead
    milestones: list[MilestoneRead]
