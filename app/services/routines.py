"""Routines: ordered steps, daily runs, links to habits and tasks (spec §3.6)."""

from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutils import local_today
from app.models.habits import Habit
from app.models.planner import Task
from app.models.routines import Routine, RoutineRun, RoutineStep
from app.models.user import User
from app.schemas.routines import RoutineCreate, RoutineToTasks, RoutineUpdate, StepIn
from app.services import events, habits, planner
from app.services.common import check_related, patch_values


def _runs_today(db: Session, routine_ids: list[int], today: date) -> dict[int, RoutineRun]:
    if not routine_ids:
        return {}
    runs = db.scalars(
        select(RoutineRun).where(RoutineRun.routine_id.in_(routine_ids), RoutineRun.date == today)
    )
    return {run.routine_id: run for run in runs}


def _read(routine: Routine, run: RoutineRun | None) -> dict:
    checked = {step.id for step in run.steps} if run else set()
    steps = [
        {"id": s.id, "order": s.order, "title": s.title, "habit_id": s.habit_id,
         "checked_today": s.id in checked}
        for s in routine.steps
    ]  # fmt: skip
    return {
        "id": routine.id, "title": routine.title, "icon": routine.icon,
        "is_active": routine.is_active, "steps": steps,
        "done_today": bool(steps) and all(s["checked_today"] for s in steps),
    }  # fmt: skip


def routine_read(db: Session, routine: Routine) -> dict:
    return _read(routine, _runs_today(db, [routine.id], local_today()).get(routine.id))


def list_routines(db: Session, user: User) -> list[dict]:
    routines = db.scalars(
        select(Routine).where(Routine.user_id == user.id).order_by(Routine.id)
    ).all()  # fmt: skip
    runs = _runs_today(db, [r.id for r in routines], local_today())
    return [_read(r, runs.get(r.id)) for r in routines]


def _steps(db: Session, user: User, steps: list[StepIn]) -> list[RoutineStep]:
    for step in steps:
        check_related(db, Habit, step.habit_id, user, "Нельзя использовать чужую привычку.")
    return [RoutineStep(order=i, title=s.title, habit_id=s.habit_id) for i, s in enumerate(steps)]


def create_routine(db: Session, user: User, data: RoutineCreate) -> Routine:
    routine = Routine(user_id=user.id, **data.model_dump(exclude={"steps"}))
    routine.steps = _steps(db, user, data.steps)
    db.add(routine)
    db.commit()
    db.refresh(routine)
    return routine


def update_routine(db: Session, user: User, routine: Routine, data: RoutineUpdate) -> Routine:
    values = patch_values(data)
    steps = values.pop("steps", None)
    for key, value in values.items():
        setattr(routine, key, value)
    if steps is not None:
        # keep the ids (and today's checks) of steps whose position and title did not change
        new = _steps(db, user, data.steps)
        old = {(s.order, s.title): s for s in routine.steps}
        result = []
        for step in new:
            kept = old.pop((step.order, step.title), None)
            if kept is not None:
                kept.habit_id = step.habit_id
                result.append(kept)
            else:
                result.append(step)
        routine.steps = result
    db.commit()
    db.refresh(routine)
    return routine


def _step_or_404(routine: Routine, step_id: int) -> RoutineStep:
    for step in routine.steps:
        if step.id == step_id:
            return step
    raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Не найдено.")


def check_step(db: Session, user: User, routine: Routine, step_id: int) -> dict:
    """Toggle today's mark of the step; a step linked to a habit also checks that habit."""
    step = _step_or_404(routine, step_id)
    today = local_today()
    run = _runs_today(db, [routine.id], today).get(routine.id)
    if run is None:
        run = RoutineRun(routine_id=routine.id, date=today)
        db.add(run)
    checked = step not in run.steps
    habit_checked = False
    if checked:
        run.steps.append(step)
        habit = db.get(Habit, step.habit_id) if step.habit_id else None
        if habit is not None and habit.user_id == user.id:
            habits.set_check(db, habit, today, True)
            habit_checked = True
    else:
        run.steps.remove(step)
    db.commit()
    if checked:
        events.emit(db, user, "routine")
    done = {s.id for s in run.steps}
    return {
        "routine_id": routine.id, "step_id": step.id, "date": today, "checked": checked,
        "habit_checked": habit_checked,
        "done_today": bool(routine.steps) and all(s.id in done for s in routine.steps),
    }  # fmt: skip


def to_tasks(db: Session, user: User, routine: Routine, data: RoutineToTasks) -> list[Task]:
    steps = routine.steps
    if data.step_ids is not None:
        steps = [_step_or_404(routine, sid) for sid in data.step_ids]
    if not steps:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="В рутине нет шагов.")
    plan = planner.get_or_create_month_plan(db, user, data.date)
    tasks = [
        Task(user_id=user.id, month_plan_id=plan.id, title=s.title, date=data.date) for s in steps
    ]
    db.add_all(tasks)
    db.commit()
    for task in tasks:
        db.refresh(task)
    return tasks
