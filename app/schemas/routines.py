"""Schemas for routines with nested steps (spec §3.6)."""

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.planner import TaskRead


class StepIn(BaseModel):
    title: str = Field(min_length=1, max_length=150, examples=["Стакан воды"])
    habit_id: int | None = Field(default=None, description="Шаг ставит отметку этой привычке")


class RoutineCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150, examples=["Morning Routine"])
    icon: str = Field(default="sakura", max_length=30, description="sakura, moon-star, …")
    is_active: bool = True
    steps: list[StepIn] = Field(default_factory=list, max_length=30)


class RoutineUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=150)
    icon: str | None = Field(default=None, max_length=30)
    is_active: bool | None = None
    steps: list[StepIn] | None = Field(default=None, max_length=30,
                                       description="Новый список шагов целиком")  # fmt: skip


class StepRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order: int
    title: str
    habit_id: int | None
    checked_today: bool = False


class RoutineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    icon: str
    is_active: bool
    steps: list[StepRead]
    done_today: bool = Field(False, description="Все шаги отмечены сегодня")


class StepCheckResult(BaseModel):
    routine_id: int
    step_id: int
    date: dt.date
    checked: bool
    habit_checked: bool = Field(False, description="Поставлена отметка привычке")
    done_today: bool


class RoutineToTasks(BaseModel):
    date: dt.date
    step_ids: list[int] | None = Field(default=None, description="По умолчанию — все шаги")


class RoutineTasks(BaseModel):
    tasks: list[TaskRead]
