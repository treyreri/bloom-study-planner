"""Month plans and tasks (spec §3.2, §3.3)."""

import math
from datetime import date, timedelta

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.timeutils import local_today, utc_now
from app.models.garden import Flower
from app.models.goals import Goal, Milestone
from app.models.planner import MonthPlan, Priority, Quote, Task
from app.models.study import Subject
from app.models.user import User
from app.schemas.planner import (
    MonthPlanCreate,
    MonthPlanUpdate,
    TaskCreate,
    TaskFilters,
    TaskUpdate,
)
from app.services import events, garden
from app.services.common import check_related, conflict, patch_values

TASKS_PER_PAGE = 20
MONTH_NAMES = (
    "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
)  # fmt: skip
DUPLICATE_MONTH = "План на этот месяц уже есть."

# numeric priority, so sorting goes low < mid < high (not alphabetically)
PRIORITY_RANK = case(
    (Task.priority == Priority.low, 1),
    (Task.priority == Priority.mid, 2),
    (Task.priority == Priority.high, 3),
    else_=2,
)


# --- month plans ------------------------------------------------------------


def default_month_title(year: int, month: int) -> str:
    return f"{MONTH_NAMES[month - 1]} {year}"


def _check_flower(db: Session, flower_id: int | None) -> None:
    if flower_id is not None and db.get(Flower, flower_id) is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Такого цветка нет.")


def list_months(db: Session, user: User) -> list[MonthPlan]:
    garden.lock_finished_months(db, user.id)  # ended months get their bouquet first
    return list(
        db.scalars(
            select(MonthPlan)
            .where(MonthPlan.user_id == user.id)
            .order_by(MonthPlan.year.desc(), MonthPlan.month.desc())
        )
    )


def create_month(db: Session, user: User, data: MonthPlanCreate) -> MonthPlan:
    _check_flower(db, data.flower_id)
    exists = db.scalar(
        select(MonthPlan.id).where(
            MonthPlan.user_id == user.id, MonthPlan.year == data.year, MonthPlan.month == data.month
        )
    )
    if exists:
        raise conflict(DUPLICATE_MONTH)
    plan = MonthPlan(user_id=user.id, **data.model_dump())
    if plan.flower_id is None:
        flower = garden.season_flower(db, data.month)
        plan.flower_id = flower.id if flower else None
    db.add(plan)
    try:
        db.commit()
    except IntegrityError as error:  # a parallel request created the same month
        db.rollback()
        raise conflict(DUPLICATE_MONTH) from error
    db.refresh(plan)
    return plan


def update_month(db: Session, plan: MonthPlan, data: MonthPlanUpdate) -> MonthPlan:
    values = patch_values(data, nullable=frozenset({"flower_id"}))
    if "flower_id" in values:
        if plan.final_stage is not None:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, detail="Букет прошедшего месяца уже собран."
            )
        _check_flower(db, values["flower_id"])
    for key, value in values.items():
        setattr(plan, key, value)
    db.commit()
    db.refresh(plan)
    return plan


def month_calendar(db: Session, plan: MonthPlan) -> dict:
    """Number of tasks and finished tasks per day."""
    rows = db.execute(
        select(Task.date, func.count(Task.id), func.count(Task.id).filter(Task.is_done))
        .where(Task.month_plan_id == plan.id)
        .group_by(Task.date)
        .order_by(Task.date)
    ).all()
    return {
        "id": plan.id,
        "year": plan.year,
        "month": plan.month,
        "days": [{"date": day, "total": total, "done": done} for day, total, done in rows],
    }


def get_or_create_month_plan(db: Session, user: User, day: date) -> MonthPlan:
    plan = db.scalar(
        select(MonthPlan).where(
            MonthPlan.user_id == user.id, MonthPlan.year == day.year, MonthPlan.month == day.month
        )
    )
    if plan is None:
        flower = garden.season_flower(db, day.month)
        plan = MonthPlan(
            user_id=user.id,
            year=day.year,
            month=day.month,
            title=default_month_title(day.year, day.month),
            flower_id=flower.id if flower else None,
        )
        db.add(plan)
        db.flush()
    return plan


# --- tasks ------------------------------------------------------------------


def _task_query(user: User):
    return (
        select(Task).where(Task.user_id == user.id).options(selectinload(Task.subject))
    )  # fmt: skip


def list_tasks(db: Session, user: User, filters: TaskFilters, today: date | None = None) -> dict:
    today = today or local_today()
    query = _task_query(user)
    if filters.date is not None:
        query = query.where(Task.date == filters.date)
    if filters.date_from is not None:
        query = query.where(Task.date >= filters.date_from)
    if filters.date_to is not None:
        query = query.where(Task.date <= filters.date_to)
    if filters.overdue is not None:
        overdue = (Task.date < today) & Task.is_done.is_(False)
        query = query.where(overdue if filters.overdue else ~overdue)
    if filters.subject_id is not None:
        query = query.where(Task.subject_id == filters.subject_id)
    if filters.priority is not None:
        query = query.where(Task.priority == filters.priority)
    if filters.is_done is not None:
        query = query.where(Task.is_done.is_(filters.is_done))
    if filters.month_plan_id is not None:
        query = query.where(Task.month_plan_id == filters.month_plan_id)
    if filters.milestone_id is not None:
        query = query.where(Task.milestone_id == filters.milestone_id)
    if filters.search:
        query = query.where(Task.title.ilike(f"%{filters.search}%"))

    ordering = {
        "date": (Task.date, Task.created_at),
        "-date": (Task.date.desc(), Task.created_at),
        "priority": (PRIORITY_RANK, Task.date, Task.created_at),
        "-priority": (PRIORITY_RANK.desc(), Task.date, Task.created_at),
        None: (Task.date, PRIORITY_RANK.desc(), Task.created_at),
    }[filters.ordering]

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(
        query.order_by(*ordering, Task.id)
        .offset((filters.page - 1) * TASKS_PER_PAGE)
        .limit(TASKS_PER_PAGE)
    ).all()
    return {
        "items": items,
        "total": total,
        "page": filters.page,
        "pages": max(1, math.ceil(total / TASKS_PER_PAGE)),
    }


def today_tasks(db: Session, user: User) -> list[Task]:
    return list(
        db.scalars(
            _task_query(user)
            .where(Task.date == local_today())
            .order_by(Task.is_done, PRIORITY_RANK.desc(), Task.created_at)
        )
    )


def _plan_for(db: Session, user: User, plan_id: int | None, day: date) -> MonthPlan:
    """The given plan (own, containing the date) or the plan of the date's month."""
    if plan_id is None:
        return get_or_create_month_plan(db, user, day)
    plan = check_related(db, MonthPlan, plan_id, user, "Нельзя использовать чужой план месяца.")
    if (plan.year, plan.month) != (day.year, day.month):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, detail="Дата задачи должна быть внутри месяца её плана."
        )
    return plan


def check_milestone(db: Session, milestone_id: int | None, user: User) -> None:
    """A task may be linked only to a milestone of the user's own goal, otherwise 400."""
    if milestone_id is None:
        return

    owner = db.scalar(
        select(Goal.user_id).join(Milestone, Milestone.goal_id == Goal.id)
        .where(Milestone.id == milestone_id)
    )  # fmt: skip
    if owner != user.id:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, detail="Нельзя использовать чужой этап цели."
        )


def create_task(db: Session, user: User, data: TaskCreate) -> Task:
    check_related(db, Subject, data.subject_id, user, "Нельзя использовать чужой предмет.")
    check_milestone(db, data.milestone_id, user)
    plan = _plan_for(db, user, data.month_plan_id, data.date)
    task = Task(user_id=user.id, **data.model_dump(exclude={"month_plan_id"}))
    task.month_plan_id = plan.id
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def _set_done(task: Task, is_done: bool) -> None:
    """done_at always follows is_done: set when completed, cleared when reopened."""
    if is_done and not task.is_done:
        task.done_at = utc_now()
    elif not is_done:
        task.done_at = None
    task.is_done = is_done


def update_task(db: Session, user: User, task: Task, data: TaskUpdate) -> Task:
    values = patch_values(data, nullable=frozenset({"subject_id", "milestone_id"}))
    if "subject_id" in values:
        check_related(db, Subject, values["subject_id"], user, "Нельзя использовать чужой предмет.")
    if "milestone_id" in values:
        check_milestone(db, values["milestone_id"], user)
    if "date" in values or "month_plan_id" in values:
        day = values.get("date", task.date)
        # moving the task to another month moves it to that month's plan
        values["month_plan_id"] = _plan_for(db, user, values.get("month_plan_id"), day).id
    if "is_done" in values:
        _set_done(task, values.pop("is_done"))
    for key, value in values.items():
        setattr(task, key, value)
    db.commit()
    db.refresh(task)
    return task


def toggle_task(db: Session, task: Task) -> Task:
    _set_done(task, not task.is_done)
    db.commit()
    db.refresh(task)
    if task.is_done:
        events.emit(db, task.user, "task")
    return task


def move_tomorrow(db: Session, user: User, task: Task) -> Task:
    """One day forward; an overdue task goes to tomorrow."""
    if task.is_done:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, detail="Выполненную задачу переносить не нужно."
        )
    new_date = max(task.date, local_today()) + timedelta(days=1)
    task.date = new_date
    task.month_plan_id = get_or_create_month_plan(db, user, new_date).id
    db.commit()
    db.refresh(task)
    return task


# --- quote of the day ---------------------------------------------------------------

FALLBACK_QUOTE = {
    "text": "Маленькие шаги каждый день превращаются в большой сад.",
    "author": "Mooni",
}


def quote_of_the_day(db: Session, today: date | None = None) -> dict:
    """The same quote for the whole day, the next one tomorrow."""
    today = today or local_today()
    count = db.scalar(select(func.count(Quote.id)))
    if not count:
        return FALLBACK_QUOTE
    quote = db.scalar(select(Quote).order_by(Quote.id).offset(today.toordinal() % count).limit(1))
    return {"text": quote.text, "author": quote.author}
