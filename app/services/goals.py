"""Goal Journey: goals, milestones and their progress (spec §3.19).

Milestone progress = done linked tasks / linked tasks (a milestone without tasks counts 100 %
when its status is done, else 0 %). Goal progress = the average progress of its milestones.
"""

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.timeutils import local_today
from app.models.goals import Goal, GoalStatus, Milestone, MilestoneStatus
from app.models.planner import MonthPlan, Task
from app.models.user import User
from app.schemas.goals import GoalCreate, GoalUpdate, MilestoneCreate, MilestoneUpdate
from app.services import events
from app.services.common import check_related, patch_values


def _task_counts(db: Session, milestone_ids: list[int]) -> dict[int, tuple[int, int]]:
    """{milestone_id: (done, total)} in one GROUP BY query."""
    if not milestone_ids:
        return {}
    rows = db.execute(
        select(Task.milestone_id, func.count(case((Task.is_done, 1))), func.count())
        .where(Task.milestone_id.in_(milestone_ids))
        .group_by(Task.milestone_id)
    ).all()
    return {mid: (done, total) for mid, done, total in rows}


def milestone_progress(milestone: Milestone, done: int, total: int) -> int:
    if total:
        return round(done * 100 / total)
    return 100 if milestone.status is MilestoneStatus.done else 0


def milestone_read(db: Session, milestone: Milestone, with_tasks: bool = False) -> dict:
    done, total = _task_counts(db, [milestone.id]).get(milestone.id, (0, 0))
    return _milestone_dict(db, milestone, done, total, with_tasks)


def _milestone_dict(db: Session, m: Milestone, done: int, total: int, with_tasks: bool) -> dict:
    tasks = []
    if with_tasks:
        tasks = db.scalars(
            select(Task).where(Task.milestone_id == m.id).order_by(Task.date, Task.id)
        )
    return {
        "id": m.id, "goal_id": m.goal_id, "title": m.title, "description": m.description,
        "start_date": m.start_date, "due_date": m.due_date, "status": m.status, "notes": m.notes,
        "order": m.order, "progress": milestone_progress(m, done, total), "tasks_done": done,
        "tasks_total": total, "tasks": list(tasks),
    }  # fmt: skip


def goal_reads(db: Session, goals: list[Goal]) -> list[dict]:
    milestones = [m for g in goals for m in g.milestones]
    counts = _task_counts(db, [m.id for m in milestones])
    result = []
    for goal in goals:
        progress = [milestone_progress(m, *counts.get(m.id, (0, 0))) for m in goal.milestones]
        result.append({
            "id": goal.id, "title": goal.title, "description": goal.description,
            "start_date": goal.start_date, "due_date": goal.due_date, "status": goal.status,
            "month_plan_id": goal.month_plan_id, "created_at": goal.created_at,
            "progress": round(sum(progress) / len(progress)) if progress else
            (100 if goal.status is GoalStatus.done else 0),
            "milestones_done": sum(m.status is MilestoneStatus.done for m in goal.milestones),
            "milestones_total": len(goal.milestones),
        })  # fmt: skip
    return result


def goal_read(db: Session, goal: Goal) -> dict:
    return goal_reads(db, [goal])[0]


def list_goals(db: Session, user: User, goal_status: GoalStatus | None = None) -> list[dict]:
    query = select(Goal).where(Goal.user_id == user.id)
    if goal_status is not None:
        query = query.where(Goal.status == goal_status)
    goals = db.scalars(query.order_by(Goal.status, Goal.due_date.nulls_last(), Goal.id)).all()
    return goal_reads(db, list(goals))


def _check_plan(db: Session, user: User, plan_id: int | None) -> None:
    check_related(db, MonthPlan, plan_id, user, "Нельзя использовать чужой план месяца.")


def _check_dates(start, due) -> None:
    if start and due and due < start:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            detail="Дата окончания не может быть раньше даты начала.")  # fmt: skip


def _set_goal_status(db: Session, user: User, goal: Goal, new: GoalStatus) -> None:
    was_done = goal.status is GoalStatus.done
    goal.status = new
    if new is GoalStatus.done and not was_done:
        db.flush()
        events.emit(db, user, "goal")


def create_goal(db: Session, user: User, data: GoalCreate) -> Goal:
    _check_plan(db, user, data.month_plan_id)
    values = data.model_dump()
    values["start_date"] = values["start_date"] or local_today()
    _check_dates(values["start_date"], values["due_date"])
    goal = Goal(user_id=user.id, **values)
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return goal


def update_goal(db: Session, user: User, goal: Goal, data: GoalUpdate) -> Goal:
    values = patch_values(data, nullable=frozenset({"due_date", "month_plan_id"}))
    if "month_plan_id" in values:
        _check_plan(db, user, values["month_plan_id"])
    _check_dates(values.get("start_date", goal.start_date), values.get("due_date", goal.due_date))
    new_status = values.pop("status", None)
    for key, value in values.items():
        setattr(goal, key, value)
    if new_status is not None:
        _set_goal_status(db, user, goal, new_status)
    db.commit()
    db.refresh(goal)
    return goal


def journey(db: Session, goal: Goal) -> dict:
    counts = _task_counts(db, [m.id for m in goal.milestones])
    return {
        "goal": goal_read(db, goal),
        "milestones": [
            _milestone_dict(db, m, *counts.get(m.id, (0, 0)), with_tasks=True)
            for m in goal.milestones
        ],
    }


# --- milestones (ownership through the goal, spec §5.10) -------------------------------


def get_milestone_or_404(db: Session, milestone_id: int, user: User) -> Milestone:
    milestone = db.get(Milestone, milestone_id)
    if milestone is None or milestone.goal.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Не найдено.")
    return milestone


def list_milestones(db: Session, user: User, goal_id: int | None = None) -> list[dict]:
    query = select(Milestone).join(Goal).where(Goal.user_id == user.id)
    if goal_id is not None:
        query = query.where(Milestone.goal_id == goal_id)
    milestones = db.scalars(query.order_by(Milestone.goal_id, Milestone.order, Milestone.id)).all()
    counts = _task_counts(db, [m.id for m in milestones])
    return [_milestone_dict(db, m, *counts.get(m.id, (0, 0)), with_tasks=False) for m in milestones]


def _milestone_done(db: Session, user: User, milestone: Milestone, new: MilestoneStatus) -> None:
    was_done = milestone.status is MilestoneStatus.done
    milestone.status = new
    if new is MilestoneStatus.done and not was_done:
        db.flush()
        events.emit(db, user, "milestone")


def create_milestone(db: Session, user: User, data: MilestoneCreate) -> Milestone:
    goal = check_related(db, Goal, data.goal_id, user, "Нельзя использовать чужую цель.")
    _check_dates(data.start_date, data.due_date)
    values = data.model_dump(exclude={"status"})
    if values["order"] is None:
        values["order"] = len(goal.milestones)
    milestone = Milestone(**values)
    db.add(milestone)
    _milestone_done(db, user, milestone, data.status)
    db.commit()
    db.refresh(milestone)
    return milestone


def update_milestone(
    db: Session, user: User, milestone: Milestone, data: MilestoneUpdate
) -> Milestone:
    values = patch_values(data, nullable=frozenset({"start_date", "due_date"}))
    _check_dates(values.get("start_date", milestone.start_date),
                 values.get("due_date", milestone.due_date))  # fmt: skip
    new_status = values.pop("status", None)
    for key, value in values.items():
        setattr(milestone, key, value)
    if new_status is not None:
        _milestone_done(db, user, milestone, new_status)
    db.commit()
    db.refresh(milestone)
    return milestone
