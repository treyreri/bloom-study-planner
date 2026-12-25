"""Garden logic: flower stage by completion, the month's flower, fixing bouquets (spec §3.9)."""

from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.timeutils import local_today
from app.models.garden import Flower, Season
from app.models.planner import MonthPlan, Task

# (minimum percent, stage), checked from the top: 0–24 sprout, 25–49 stem, 50–79 bud, 80+ bloom
STAGE_THRESHOLDS = ((80, "bloom"), (50, "bud"), (25, "stem"), (0, "sprout"))


def completion_percent(done: int, total: int) -> float:
    return done * 100 / total if total else 0.0


def stage_for_percent(percent: float) -> str:
    for minimum, stage in STAGE_THRESHOLDS:
        if percent >= minimum:
            return stage
    return "sprout"


def list_flowers(db: Session) -> list[Flower]:
    return list(db.scalars(select(Flower).order_by(Flower.order, Flower.id)))


def season_for_month(db: Session, month: int) -> Season | None:
    return next((s for s in db.scalars(select(Season)) if s.contains(month)), None)


def season_flower(db: Session, month: int) -> Flower | None:
    """The flower of the season the month falls in (winter → orchid)."""
    season = season_for_month(db, month)
    if season is None:
        return None
    return db.scalar(
        select(Flower).where(Flower.season_id == season.id).order_by(Flower.order).limit(1)
    )


def plan_flower(db: Session, plan: MonthPlan) -> Flower | None:
    """The flower that grows in this month: the chosen one, otherwise the season's flower."""
    return plan.flower or season_flower(db, plan.month)


def task_counts(db: Session, plan_id: int) -> tuple[int, int]:
    total, done = db.execute(
        select(func.count(Task.id), func.count(Task.id).filter(Task.is_done))
        .where(Task.month_plan_id == plan_id)
    ).one()  # fmt: skip
    return total, done


def month_garden(db: Session, plan: MonthPlan) -> dict:
    total, done = task_counts(db, plan.id)
    percent = completion_percent(done, total)
    stage = plan.final_stage or stage_for_percent(percent)
    flower = plan_flower(db, plan)
    return {
        "total": total,
        "done": done,
        "percent": int(percent),
        "stage": stage,
        "flower": flower.code if flower else None,
        "sprite": flower.sprite(stage) if flower else None,
        "is_final": plan.final_stage is not None,
    }


def lock_finished_months(db: Session, user_id: int, today: date | None = None) -> int:
    """
    Fix the bouquet of every month that has ended: its final stage and the flower that grew.
    After this the bouquet no longer changes, even if old tasks are edited.
    """
    today = today or local_today()
    plans = db.scalars(
        select(MonthPlan).where(
            MonthPlan.user_id == user_id,
            MonthPlan.final_stage.is_(None),
            or_(
                MonthPlan.year < today.year,
                (MonthPlan.year == today.year) & (MonthPlan.month < today.month),
            ),
        )
    ).all()
    for plan in plans:
        total, done = task_counts(db, plan.id)
        plan.final_stage = stage_for_percent(completion_percent(done, total))
        flower = plan_flower(db, plan)
        plan.flower_id = flower.id if flower else None
    if plans:
        db.commit()
    return len(plans)


def bouquets(db: Session, user_id: int) -> list[dict]:
    """«Мой сад»: every ended month, oldest first; bouquets survive any break (spec §3.9)."""
    lock_finished_months(db, user_id)
    plans = db.scalars(
        select(MonthPlan)
        .where(MonthPlan.user_id == user_id, MonthPlan.final_stage.is_not(None))
        .order_by(MonthPlan.year, MonthPlan.month)
    ).all()  # fmt: skip
    rows = []
    for plan in plans:
        total, done = task_counts(db, plan.id)
        flower = plan_flower(db, plan)
        rows.append({
            "month_id": plan.id, "year": plan.year, "month": plan.month, "title": plan.title,
            "stage": plan.final_stage, "flower": flower.code if flower else None,
            "sprite": flower.sprite(plan.final_stage) if flower else None,
            "percent": int(completion_percent(done, total)),
        })  # fmt: skip
    return rows
